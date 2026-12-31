"""What burns, flies and speaks beside the heroes, and which letter is which colour."""

from town import INK, C, h

E = {}
K = {
    "f": C["red"][3],
    "F": C["red"][4],
    "y": C["gold"][3],
    "Y": C["gold"][5],
    "o": C["wood"][3],
    "O": C["wood"][1],
    "m": C["stone"][4],
    "M": C["stone"][5],
    "n": C["stone"][2],
    "w": h("fffaf0"),
    "W": h("c9c3d6"),
    "a": h("dc1f3a"),
    "A": h("a3122f"),
    "k": INK,
    "b": C["blue"][3],
}
E["fire1"] = [
    "......f.......",
    "......ff......",
    ".....fFf......",
    "....fFFf..f...",
    "....fFyFf.....",
    "...fFyyFff....",
    "..ffFyYyFff...",
    "..fFyYYyyFf...",
    "..fFyYYYyFf...",
    "..OoFyYyFoO...",
    ".OoooOooOoooO.",
    "..OO.OooO.OO..",
]
E["fire2"] = [
    "..............",
    "....f.........",
    "....ff..f.....",
    "...fFf.ff.....",
    "...fFFffFf....",
    "...fFyFFFf....",
    "..fFyyyFFff...",
    "..fFyYyyyFf...",
    "..fFyYYYyFf...",
    "..OoFyYyFoO...",
    ".OoooOooOoooO.",
    "..OO.OooO.OO..",
]
E["fire3"] = [
    "......f.......",
    "..............",
    ".....ff.......",
    "....ffFf......",
    "...ffFFff.....",
    "..ffFyFFf.....",
    "..fFyyyyFf....",
    "..fFyYYyFff...",
    "..fFyYYYyFf...",
    "..OoFyYyFoO...",
    ".OoooOooOoooO.",
    "..OO.OooO.OO..",
]
E["call"] = [
    "...aaaaaa...",
    ".aaaaaaaaaa.",
    "aaaaawwaaaaa",
    "aaaaawwaaaaa",
    "aaaaawwaaaaa",
    "aaaaawwaaaaa",
    "aaaaaaaaaaaA",
    "aaaaawwaaaAA",
    ".aaaawwaaAA.",
    "...aaaaAA...",
    "....aaA.....",
    "....aA......",
    "....A.......",
]
E["hurt"] = [
    "..wwwwww..",
    ".wwwaawww.",
    "wwwwaawwwW",
    "wwaaaaaawW",
    "wwaaaaaawW",
    "wwwwaawwWW",
    ".wwwaawWW.",
    "..wwWWWW..",
]
E["ask"] = [".wwwwwww.", "wwwkkkwww", "wwkwwwkwW", "wwwwwkwwW", "wwwwkwwWW", "wwwwwwwWW", ".wwwkwWW.", "..wwWWW.."]
E["zz"] = ["bbbb...", "..b....", ".b..bbb", "bbbb.b.", "....bbb"]
E["hammer_up"] = ["nmmmM", "nmmmM", "nmmmM", "..o..", "..o..", "..O.."]
E["hammer_down"] = ["....MMM", "....mmm", "Oooommm", "....mmm", "....nnn"]
E["spark1"] = ["y..y..y", ".Y...Y.", "..Y.Y..", "y.....y"]
E["spark2"] = ["...Y...", "y.....y", ".......", ".y...y."]
E["star1"] = ["...y...", "...Y...", ".yYYYy.", "...Y...", "...y..."]
E["star2"] = [".......", "...y...", "..yYy..", "...y...", "......."]
