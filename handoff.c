/* Passes an open terminal to another process over a Unix socket, and works on a terminal that came
 * that way, which the `pty` package cannot take in (Linux and macOS). C, because `struct msghdr` and `struct cmsghdr` have a different layout on each system and hold
 * pointers, which only the system headers get right. */
#if defined(__linux__) && !defined(_GNU_SOURCE)
#define _GNU_SOURCE
#endif
#if defined(__APPLE__) && !defined(_DARWIN_C_SOURCE)
#define _DARWIN_C_SOURCE
#endif

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <termios.h>
#include <unistd.h>
#ifdef __APPLE__
#include <libproc.h>
#else
#include <dirent.h>
#endif

#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0 /* macOS sets SO_NOSIGPIPE on the socket instead. */
#endif
#ifndef MSG_CMSG_CLOEXEC
#define MSG_CMSG_CLOEXEC 0
#endif

/* Room for more descriptors than are ever sent, so that extra ones arrive and can be closed. */
#define MOST_FDS 8
#define MOST_GROUPS 256

/* Returns the bytes sent, or -1 with errno set. The descriptor travels with the first byte. */
int64_t plasmux_send_fd(int32_t sock, int32_t fd, const uint8_t *data, size_t len) {
    union {
        struct cmsghdr align;
        char bytes[CMSG_SPACE(sizeof(int))];
    } control;
    struct iovec iov = { (void *)(uintptr_t)data, len };
    struct msghdr msg;
    if (len == 0) {
        errno = EINVAL;
        return -1;
    }
    memset(&control, 0, sizeof(control));
    memset(&msg, 0, sizeof(msg));
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_control = control.bytes;
    msg.msg_controllen = sizeof(control.bytes);
    struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
    c->cmsg_level = SOL_SOCKET;
    c->cmsg_type = SCM_RIGHTS;
    c->cmsg_len = CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(c), &fd, sizeof(int));
#ifdef SO_NOSIGPIPE
    int on = 1;
    (void)setsockopt(sock, SOL_SOCKET, SO_NOSIGPIPE, &on, sizeof(on));
#endif
    ssize_t n;
    do {
        n = sendmsg(sock, &msg, MSG_NOSIGNAL);
    } while (n < 0 && errno == EINTR);
    return n;
}

/* Returns the bytes read, 0 at the end, or -1 with errno set. `out_fd` is the descriptor that came
 * with them, close-on-exec, or -1 when none did. */
int64_t plasmux_recv_fd(int32_t sock, uint8_t *data, size_t len, int32_t *out_fd) {
    union {
        struct cmsghdr align;
        char bytes[CMSG_SPACE(sizeof(int) * MOST_FDS)];
    } control;
    struct iovec iov = { data, len };
    struct msghdr msg;
    *out_fd = -1;
    memset(&msg, 0, sizeof(msg));
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_control = control.bytes;
    msg.msg_controllen = sizeof(control.bytes);
    ssize_t n;
    do {
        n = recvmsg(sock, &msg, MSG_CMSG_CLOEXEC);
    } while (n < 0 && errno == EINTR);
    if (n < 0) return -1;
    for (struct cmsghdr *c = CMSG_FIRSTHDR(&msg); c != NULL; c = CMSG_NXTHDR(&msg, c)) {
        if (c->cmsg_level != SOL_SOCKET || c->cmsg_type != SCM_RIGHTS) continue;
        size_t count = (c->cmsg_len - CMSG_LEN(0)) / sizeof(int);
        for (size_t i = 0; i < count; ++i) {
            int got;
            memcpy(&got, CMSG_DATA(c) + i * sizeof(int), sizeof(int));
            if (*out_fd >= 0) {
                close(got);
                continue;
            }
            (void)fcntl(got, F_SETFD, FD_CLOEXEC);
            *out_fd = got;
        }
    }
    return n;
}

/* 1 when `pid` leads the session that the terminal belongs to. The foreground group is asked for,
 * because macOS does not tell the session of a terminal from this side of it. */
int32_t plasmux_leads(int32_t fd, int32_t pid) {
    if (pid <= 1 || getsid(pid) != pid) return 0;
    pid_t front = tcgetpgrp(fd);
    if (front <= 0) return 0;
    pid_t sid = getsid(front);
    /* The first process of the group in front may have ended before the rest of it. */
    if (sid < 0) return errno == ESRCH;
    return sid == pid;
}

int32_t plasmux_resize(int32_t fd, uint32_t rows, uint32_t cols) {
    struct winsize ws;
    memset(&ws, 0, sizeof(ws));
    ws.ws_row = (unsigned short)rows;
    ws.ws_col = (unsigned short)cols;
    return ioctl(fd, TIOCSWINSZ, &ws);
}

/* 1 when the process is gone, or waits only for its parent to notice that it is. */
int32_t plasmux_ended(int32_t pid) {
    if (pid <= 1 || getsid(pid) != pid) return 1;
#ifdef __linux__
    char path[32];
    char text[512];
    (void)snprintf(path, sizeof(path), "/proc/%d/stat", (int)pid);
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 0;
    ssize_t n = read(fd, text, sizeof(text) - 1);
    close(fd);
    if (n <= 0) return 0;
    text[n] = '\0';
    const char *name_end = strrchr(text, ')');
    return name_end != NULL && name_end[1] == ' ' && (name_end[2] == 'Z' || name_end[2] == 'X');
#else
    return 0;
#endif
}

/* Signals the group of `pid` when it is in the session and its group has not had the signal. */
static void signal_member(pid_t sid, pid_t pid, int sig, pid_t *had, size_t *count) {
    if (pid <= 1 || getsid(pid) != sid) return;
    pid_t group = getpgid(pid);
    if (group <= 1) return;
    for (size_t i = 0; i < *count; ++i) {
        if (had[i] == group) return;
    }
    if (*count < MOST_GROUPS) had[(*count)++] = group;
    (void)kill(-group, sig);
}

/* Every group in the session that `sid` leads. The leader's own goes last, or the session could be
 * gone before the rest has been found. */
int32_t plasmux_signal(int32_t sid, int32_t sig) {
    pid_t had[MOST_GROUPS];
    size_t count = 1;
    if (sid <= 1 || getsid(sid) != sid || getsid(0) == sid) return -1;
    had[0] = sid;
#ifdef __APPLE__
    int room = proc_listallpids(NULL, 0);
    if (room > 0) {
        size_t most = (size_t)room + 64;
        pid_t *all = calloc(most, sizeof(pid_t));
        int n = all != NULL ? proc_listallpids(all, (int)(most * sizeof(pid_t))) : 0;
        for (int i = 0; i < n; ++i) signal_member(sid, all[i], sig, had, &count);
        free(all);
    }
#else
    DIR *dir = opendir("/proc");
    if (dir != NULL) {
        struct dirent *entry;
        while ((entry = readdir(dir)) != NULL) {
            if (entry->d_name[0] < '1' || entry->d_name[0] > '9') continue;
            signal_member(sid, (pid_t)strtol(entry->d_name, NULL, 10), sig, had, &count);
        }
        closedir(dir);
    }
#endif
    return kill(-sid, sig);
}
