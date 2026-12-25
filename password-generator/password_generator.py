#!/usr/bin/env python3
"""Generate strong random passwords and passphrases from the command line.

Randomness comes from Python's ``secrets`` module, which is backed by the
operating system's cryptographically secure random number generator. The
ordinary ``random`` module is never used for password material.

Examples:
    python3 password_generator.py
    python3 password_generator.py --length 24 --count 5
    python3 password_generator.py --no-symbols --exclude-ambiguous
    python3 password_generator.py --passphrase --words 6
    python3 password_generator.py --length 20 --strength
"""

from __future__ import annotations

import argparse
import math
import secrets
import string
import sys
from dataclasses import dataclass

LOWERCASE = string.ascii_lowercase
UPPERCASE = string.ascii_uppercase
DIGITS = string.digits
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.<>?/"

# Characters that are easy to confuse when reading a password aloud or
# copying it from a screen: 0/O, 1/l/I, and similar.
AMBIGUOUS = "0O1lI|"

# A small built-in word list for passphrase mode. Each word is picked with
# secrets.choice(), so a passphrase of N words carries N * log2(len(WORDS))
# bits of entropy from word selection alone.
WORDS = (
    "acorn", "album", "almond", "anchor", "anvil", "apricot",
    "arch", "armor", "arrow", "aspen", "atlas", "autumn",
    "award", "badge", "baker", "bamboo", "banana", "banjo",
    "barley", "barrel", "basin", "bay", "beacon", "beam",
    "bear", "bell", "bicycle", "birch", "blanket", "blender",
    "blueberry", "boat", "book", "boulder", "bowl", "bracket",
    "brass", "breeze", "bridge", "bronze", "brook", "brother",
    "bucket", "buffalo", "bulb", "bunker", "burrow", "button",
    "cable", "cactus", "cake", "camel", "camp", "candle",
    "cannon", "canvas", "canyon", "carbon", "cargo", "carrot",
    "catch", "cattle", "cedar", "cellar", "census", "cereal",
    "chamber", "channel", "chart", "cheese", "cherry", "chess",
    "chicken", "chocolate", "chorus", "cider", "cipher", "circus",
    "civil", "clam", "claw", "climate", "clock", "cloth",
    "clover", "club", "cobalt", "coconut", "coffee", "collar",
    "column", "comet", "comfort", "command", "compass", "concrete",
    "congress", "cookie", "copper", "coral", "corn", "cosmos",
    "cotton", "country", "couple", "cousin", "cradle", "crane",
    "creek", "crime", "crystal", "cube", "cupboard", "curtain",
    "cycle", "dagger", "dairy", "daisy", "dandelion", "dawn",
    "debate", "decade", "degree", "delight", "delta", "denim",
    "derby", "desert", "desk", "dew", "diamond", "dice",
    "dignity", "dinosaur", "disco", "distance", "diver", "dog",
    "dolphin", "domain", "door", "dove", "draft", "dragon",
    "dream", "drift", "drink", "drizzle", "duck", "dungeon",
    "dust", "dynamo", "eagle", "earth", "east", "echo",
    "eclipse", "editor", "effort", "elbow", "election", "elite",
    "elm", "ember", "emblem", "emerald", "engine", "enigma",
    "envelope", "epoch", "error", "essay", "ethics", "evidence",
    "example", "exit", "export", "fabric", "factor", "faculty",
    "falcon", "family", "famous", "farm", "father", "feast",
    "feather", "february", "fern", "festival", "field", "fiesta",
    "file", "filter", "finger", "fire", "first", "fitness",
    "fjord", "flame", "flash", "fleece", "flesh", "flint",
    "flock", "floor", "flower", "foam", "fog", "fold",
    "follow", "fool", "force", "forest", "fork", "fortune",
    "fossil", "foster", "fox", "frame", "freight", "fresh",
    "friend", "frontier", "fruit", "funnel", "furnace", "fusion",
    "gadget", "galaxy", "game", "garage", "garden", "garnet",
    "gas", "gather", "gaze", "gender", "genius", "gentle",
    "gesture", "gift", "giraffe", "glacier", "glad", "glass",
    "glimpse", "glory", "glow", "goblet", "golf", "goose",
    "gospel", "gourd", "gown", "grace", "grand", "granite",
    "grape", "grasp", "grease", "green", "grief", "grin",
    "grocery", "group", "growth", "guest", "guild", "guitar",
    "gum", "gutter", "habit", "hail", "hall", "hamster",
    "harbor", "hard", "harvest", "haven", "hazard", "hazel",
    "health", "heaven", "heel", "heir", "helper", "herd",
    "hero", "heron", "hexagon", "hill", "hippo", "hobby",
    "hog", "holly", "honey", "hoof", "hope", "horizon",
    "horse", "hospital", "hotel", "house", "hub", "humor",
    "hunter", "hurdle", "husband", "hut", "hydrant", "ice",
    "idea", "idol", "ignore", "imagine", "import", "inch",
    "indigo", "industry", "inflame", "initial", "inlet", "insect",
    "insight", "instant", "intake", "intend", "internal", "interpret",
    "intro", "invest", "iris", "iron", "island", "ivory",
    "jacket", "jade", "jaguar", "jam", "jar", "jasmine",
    "jeans", "job", "joint", "journal", "judge", "july",
    "jump", "jungle", "juniper", "justice", "karma", "kayak",
    "keen", "kettle", "kidney", "kingdom", "kiss", "kite",
    "knee", "knock", "koala", "lace", "lady", "lagoon",
    "lamp", "land", "lantern", "laptop", "laser", "late",
    "laugh", "laurel", "lava", "lawsuit", "lazy", "leaf",
    "leather", "ledge", "legacy", "legend", "lemon", "leopard",
    "letter", "lever", "license", "life", "light", "lilac",
    "lily", "linden", "line", "lion", "list", "little",
    "lizard", "load", "lobster", "log", "lonely", "look",
    "lottery", "lotus", "love", "luggage", "lunar", "lunch",
    "lyric", "magic", "magnet", "mail", "major", "mammal",
    "mango", "mansion", "maple", "marble", "margin", "marriage",
    "mask", "mass", "mate", "matrix", "maximum", "meadow",
    "meal", "meat", "medal", "melody", "memory", "mentor",
    "mercy", "merit", "mesh", "metal", "meteor", "metro",
    "mighty", "milk", "mime", "mince", "mineral", "minor",
    "minute", "mirror", "mist", "mite", "moat", "mock",
    "modest", "moisture", "mold", "moment", "monitor", "monsoon",
    "monster", "mood", "moral", "mosaic", "mosque", "moss",
    "moth", "motion", "mound", "mouse", "movie", "muffin",
    "mural", "mushroom", "mustard", "myth", "name", "narrow",
    "nature", "near", "nebula", "nectar", "neighbor", "neon",
    "nest", "network", "never", "next", "niche", "nimbus",
    "noble", "nomad", "noodle", "north", "note", "notion",
    "now", "nurse", "oak", "oasis", "obey", "oboe",
    "obsidian", "ocean", "offer", "often", "olive", "olympic",
    "onion", "only", "onyx", "opal", "opera", "opponent",
    "orange", "orbit", "orchid", "order", "origin", "osprey",
    "ostrich", "otter", "ounce", "outer", "output", "over",
    "owner", "oxygen", "ozone", "pack", "pail", "paint",
    "palace", "palm", "panda", "panther", "papaya", "parade",
    "pardon", "park", "part", "passage", "patch", "patrol",
    "pause", "paw", "peace", "peanut", "pearl", "pebble",
    "pedal", "pencil", "penny", "pepper", "perch", "perfume",
    "person", "petal", "phoenix", "phone", "piano", "pickle",
    "picture", "pier", "pigeon", "pine", "pink", "pioneer",
    "pirate", "pitch", "plain", "plane", "plant", "plate",
    "plaza", "pleasant", "pledge", "plow", "plum", "plural",
    "pocket", "poet", "polar", "police", "polish", "poll",
    "pond", "poplar", "popular", "port", "position", "post",
    "pouch", "pour", "power", "prairie", "prayer", "predator",
    "premise", "prepare", "pretty", "price", "priest", "prince",
    "prism", "private", "probe", "process", "profit", "project",
    "prompt", "property", "protect", "prove", "public", "pull",
    "pulse", "punch", "puppy", "purpose", "push", "pyramid",
    "quantum", "quarter", "quartz", "query", "queue", "quilt",
    "quiver", "quota", "rabbit", "radar", "rail", "rain",
    "rally", "ranch", "rapid", "rash", "raven", "raw",
    "react", "realm", "reason", "recall", "record", "reed",
    "reef", "refer", "regal", "register", "regular", "reject",
    "relief", "remain", "remedy", "render", "repair", "replace",
    "rescue", "reserve", "resist", "resource", "rest", "resume",
    "retire", "reunion", "review", "rhubarb", "rib", "rice",
    "ridge", "rifle", "rigid", "rinse", "risk", "rival",
    "river", "roast", "robin", "robust", "rocket", "rogue",
    "roll", "rookie", "rope", "rosemary", "rotate", "round",
    "rowan", "royal", "ruby", "rug", "rumble", "runway",
    "rush", "ruthless", "safari", "saffron", "sage", "sail",
    "salmon", "salon", "salute", "sand", "sandal", "sapphire",
    "satin", "sauna", "save", "scan", "scent", "scholar",
    "science", "scrap", "script", "sculpt", "seal", "seat",
    "section", "seed", "select", "seminar", "sense", "sentence",
    "sequoia", "series", "servant", "session", "sever", "shadow",
    "shallow", "shark", "shave", "sheep", "shelf", "sheriff",
    "shine", "shirt", "shoe", "shore", "shoulder", "shove",
    "shrine", "shuffle", "side", "sierra", "sight", "silk",
    "silver", "sing", "sink", "sister", "six", "sketch",
    "skill", "skirt", "sky", "slate", "sled", "slice",
    "slight", "sling", "slope", "slow", "small", "smell",
    "smoke", "snack", "snake", "snow", "soap", "social",
    "sofa", "solar", "solid", "solution", "son", "soothe",
    "sort", "sound", "south", "spare", "sparrow", "spawn",
    "spear", "speech", "spell", "sphere", "spice", "spin",
    "spiral", "split", "sponsor", "spot", "spring", "spruce",
    "square", "squirrel", "stack", "staff", "stair", "stamp",
    "star", "state", "stay", "steak", "steel", "steer",
    "stereo", "stick", "sting", "stomach", "stone", "storm",
    "stove", "strand", "straw", "stream", "stretch", "stride",
    "string", "strive", "strong", "struggle", "studio", "style",
    "submit", "subway", "such", "sugar", "sulfur", "summit",
    "sun", "sunset", "supreme", "surge", "surround", "suspect",
    "swamp", "swap", "sway", "sweep", "swell", "swim",
    "switch", "symptom", "system", "tackle", "take", "talent",
    "tall", "tamarind", "tank", "target", "task", "tattoo",
    "teal", "team", "tear", "technical", "teen", "temple",
    "tempt", "tender", "tenor", "term", "test", "thank",
    "theater", "therapy", "thermal", "thief", "thing", "third",
    "thistle", "thorough", "thousand", "three", "thrive", "throne",
    "thrust", "thus", "tide", "tidy", "tiger", "tight",
    "timber", "time", "tin", "tip", "tissue", "today",
    "toe", "tomato", "tone", "tonight", "tooth", "topaz",
    "topic", "torch", "tortoise", "total", "tough", "tower",
    "toy", "track", "traffic", "trait", "transfer", "trash",
    "tread", "treat", "trek", "trend", "trick", "trim",
    "trip", "trouble", "truck", "trumpet", "trust", "tube",
    "tuna", "tundra", "tunnel", "turtle", "tutor", "twice",
    "twilight", "twin", "twist", "typical", "umber", "umbrella",
    "under", "union", "unit", "unknown", "until", "upgrade",
    "upon", "urban", "use", "usual", "utmost", "vacuum",
    "valley", "value", "vanilla", "vapor", "vase", "vault",
    "vehicle", "velvet", "venture", "verb", "verbena", "very",
    "veteran", "vibrate", "victim", "view", "vine", "vinyl",
    "violet", "violin", "visa", "vision", "vista", "vital",
    "vocal", "volcano", "vote", "wade", "wagon", "wake",
    "wall", "walnut", "wander", "ward", "warp", "wasp",
    "watch", "waterfall", "wave", "way", "weapon", "weasel",
    "weave", "wedge", "week", "weird", "welfare", "west",
    "whale", "wheel", "whip", "whisper", "white", "widow",
    "wife", "willow", "win", "window", "winner", "winter",
    "wisdom", "wish", "wisteria", "wolf", "wonder", "wool",
    "work", "worry", "wreath", "wren", "wrestle", "write",
    "yarn", "yeast", "yield", "yogurt", "youth", "zenith",
    "zephyr", "zinc", "zipper", "zircon",
)

MIN_LENGTH = 4
MAX_LENGTH = 256
MIN_WORDS = 3
MAX_WORDS = 20
MAX_COUNT = 100


class PasswordError(ValueError):
    """Raised when the requested password options are not usable."""


@dataclass(frozen=True)
class PasswordOptions:
    length: int = 16
    lowercase: bool = True
    uppercase: bool = True
    digits: bool = True
    symbols: bool = True
    exclude_ambiguous: bool = False
    require_each_class: bool = True


@dataclass(frozen=True)
class StrengthReport:
    entropy_bits: float
    score: int  # 0 (very weak) to 4 (excellent)
    label: str


def character_classes(options: PasswordOptions) -> list[str]:
    """Return the non-empty character classes selected by ``options``."""
    selected = []
    if options.lowercase:
        selected.append(LOWERCASE)
    if options.uppercase:
        selected.append(UPPERCASE)
    if options.digits:
        selected.append(DIGITS)
    if options.symbols:
        selected.append(SYMBOLS)

    if options.exclude_ambiguous:
        selected = [
            "".join(ch for ch in cls if ch not in AMBIGUOUS) for cls in selected
        ]
    return [cls for cls in selected if cls]


def validate_options(options: PasswordOptions) -> list[str]:
    """Check options and return their character classes."""
    if not MIN_LENGTH <= options.length <= MAX_LENGTH:
        raise PasswordError(
            f"Length must be between {MIN_LENGTH} and {MAX_LENGTH} characters."
        )
    classes = character_classes(options)
    if not classes:
        raise PasswordError("Select at least one character class.")
    if options.require_each_class and options.length < len(classes):
        raise PasswordError(
            "Length is too short to include every selected character class; "
            f"use at least {len(classes)} characters."
        )
    return classes


def _shuffle(chars: list[str]) -> list[str]:
    """Fisher-Yates shuffle driven by ``secrets`` (not ``random``)."""
    for i in range(len(chars) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        chars[i], chars[j] = chars[j], chars[i]
    return chars


def generate_password(options: PasswordOptions | None = None) -> str:
    """Generate one password matching ``options``.

    When ``require_each_class`` is set, at least one character from every
    selected class is guaranteed to appear. The guaranteed characters are
    shuffled into random positions so their location leaks nothing.
    """
    options = options or PasswordOptions()
    classes = validate_options(options)
    pool = "".join(classes)

    chars: list[str] = []
    if options.require_each_class:
        chars.extend(secrets.choice(cls) for cls in classes)
    while len(chars) < options.length:
        chars.append(secrets.choice(pool))
    return "".join(_shuffle(chars))


def generate_passphrase(
    words: int = 6,
    separator: str = "-",
    capitalize: bool = False,
    include_digit: bool = False,
) -> str:
    """Generate a passphrase such as ``cedar-orbit-lantern-river-onyx``."""
    if not MIN_WORDS <= words <= MAX_WORDS:
        raise PasswordError(
            f"Word count must be between {MIN_WORDS} and {MAX_WORDS}."
        )
    if len(separator) > 3:
        raise PasswordError("Separator must be at most 3 characters.")
    chosen = [secrets.choice(WORDS) for _ in range(words)]
    if capitalize:
        chosen = [word.capitalize() for word in chosen]
    phrase = separator.join(chosen)
    if include_digit:
        phrase += separator + secrets.choice(DIGITS)
    return phrase


def estimate_entropy_bits(password: str, pool_size: int) -> float:
    """Entropy of a uniformly random password: length * log2(pool size)."""
    if pool_size < 2 or not password:
        return 0.0
    return len(password) * math.log2(pool_size)


def passphrase_entropy_bits(words: int, include_digit: bool = False) -> float:
    bits = words * math.log2(len(WORDS))
    if include_digit:
        bits += math.log2(len(DIGITS))
    return bits


def strength_label(entropy_bits: float) -> tuple[int, str]:
    if entropy_bits < 40:
        return 0, "very weak"
    if entropy_bits < 60:
        return 1, "weak"
    if entropy_bits < 80:
        return 2, "reasonable"
    if entropy_bits < 110:
        return 3, "strong"
    return 4, "excellent"


def strength_report(entropy_bits: float) -> StrengthReport:
    score, label = strength_label(entropy_bits)
    return StrengthReport(
        entropy_bits=round(entropy_bits, 1), score=score, label=label
    )


def password_strength(
    password: str, options: PasswordOptions | None = None
) -> StrengthReport:
    """Strength of a generated password, based on its generation pool."""
    options = options or PasswordOptions()
    pool_size = len("".join(character_classes(options)))
    return strength_report(estimate_entropy_bits(password, pool_size))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate strong random passwords or passphrases."
    )
    parser.add_argument(
        "-l", "--length", type=int, default=16,
        help="password length (default: 16)",
    )
    parser.add_argument(
        "-n", "--count", type=int, default=1,
        help="how many passwords to generate (default: 1)",
    )
    parser.add_argument("--no-lowercase", action="store_true",
                        help="exclude lowercase letters")
    parser.add_argument("--no-uppercase", action="store_true",
                        help="exclude uppercase letters")
    parser.add_argument("--no-digits", action="store_true",
                        help="exclude digits")
    parser.add_argument("--no-symbols", action="store_true",
                        help="exclude symbols")
    parser.add_argument(
        "--exclude-ambiguous", action="store_true",
        help="exclude look-alike characters such as 0/O and 1/l/I",
    )
    parser.add_argument(
        "--no-require-each", action="store_true",
        help="do not guarantee one character from each selected class",
    )
    parser.add_argument("--passphrase", action="store_true",
                        help="generate a word passphrase instead of a password")
    parser.add_argument("--words", type=int, default=6,
                        help="words per passphrase (default: 6)")
    parser.add_argument("--separator", default="-",
                        help="passphrase separator (default: -)")
    parser.add_argument("--capitalize", action="store_true",
                        help="capitalize each passphrase word")
    parser.add_argument("--include-digit", action="store_true",
                        help="append a random digit to the passphrase")
    parser.add_argument(
        "--strength", action="store_true",
        help="print an entropy/strength line after each result",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 1 <= args.count <= MAX_COUNT:
        print(f"Error: count must be between 1 and {MAX_COUNT}.",
              file=sys.stderr)
        return 2

    try:
        for _ in range(args.count):
            if args.passphrase:
                result = generate_passphrase(
                    words=args.words,
                    separator=args.separator,
                    capitalize=args.capitalize,
                    include_digit=args.include_digit,
                )
                report = strength_report(
                    passphrase_entropy_bits(args.words, args.include_digit)
                )
            else:
                options = PasswordOptions(
                    length=args.length,
                    lowercase=not args.no_lowercase,
                    uppercase=not args.no_uppercase,
                    digits=not args.no_digits,
                    symbols=not args.no_symbols,
                    exclude_ambiguous=args.exclude_ambiguous,
                    require_each_class=not args.no_require_each,
                )
                result = generate_password(options)
                report = password_strength(result, options)
            print(result)
            if args.strength:
                print(
                    f"  strength: {report.label} "
                    f"({report.score}/4, ~{report.entropy_bits} bits of entropy)"
                )
    except PasswordError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
