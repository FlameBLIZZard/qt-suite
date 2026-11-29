"""Words and facts for the mini-games. All written for QT Party; add more any time.

FIBS: each fact has a blank (____), the true answer, other spellings that also
count as the truth, and two house fibs the game uses when there are few players.
"""

WORDS = {
    "easy": [
        "cat", "sun", "tree", "house", "fish", "car", "boat", "pizza", "apple", "star", "moon", "cloud", "snake",
        "flower", "ghost", "rocket", "banana", "spider", "robot", "cake", "egg", "hat", "shoe", "phone", "key",
        "duck", "bird", "candle", "ladder", "kite", "glasses", "umbrella", "heart", "door", "chair", "cup", "bread",
        "rainbow", "snowman", "pencil", "book", "clock", "balloon", "bell", "crown", "drum", "guitar", "frog",
        "turtle", "whale", "volcano", "mountain", "island", "bridge", "train", "bus", "bicycle", "dog", "cow",
    ],
    "medium": [
        "castle", "dragon", "pirate", "wizard", "mermaid", "skateboard", "lighthouse", "octopus", "cactus",
        "popcorn", "sandwich", "toothbrush", "headphones", "backpack", "campfire", "tornado", "waterfall",
        "spaceship", "dinosaur", "penguin", "giraffe", "kangaroo", "elephant", "hamburger", "ice cream", "donut",
        "sushi", "noodles", "teapot", "microwave", "magnet", "anchor", "parachute", "helicopter", "submarine",
        "tent", "igloo", "pyramid", "windmill", "scarecrow", "treasure", "map", "compass", "telescope", "zombie",
        "vampire", "alien", "unicorn", "superhero", "ninja", "astronaut", "dentist", "chef", "firefighter",
        "selfie", "traffic light", "roller coaster", "ferris wheel", "hot air balloon", "fireworks", "birthday",
    ],
    "hard": [
        "homework", "nightmare", "gravity", "echo", "shadow", "jealous", "traffic jam", "sunburn", "hiccup",
        "sneeze", "monday", "wifi", "password", "deadline", "sleepwalking", "brain freeze", "time travel",
        "black hole", "earthquake", "recycling", "invisible", "upside down", "photosynthesis", "karaoke",
        "high five", "tug of war", "hide and seek", "blind date", "power cut", "group chat",
    ],
}

FIBS = [
    {"q": "A group of flamingos is called a ____.", "a": "flamboyance", "alt": [], "house": ["blush", "parade"]},
    {"q": "Wombats are famous for producing poop shaped like ____.", "a": "cubes", "alt": ["cube", "squares", "dice"], "house": ["stars", "hearts"]},
    {"q": "An octopus has ____ hearts.", "a": "three", "alt": ["3"], "house": ["two", "nine"]},
    {"q": "The national animal of Scotland is the ____.", "a": "unicorn", "alt": [], "house": ["haggis", "red deer"]},
    {"q": "Honey found in ancient Egyptian tombs was still ____.", "a": "edible", "alt": ["eatable", "safe to eat"], "house": ["warm", "glowing"]},
    {"q": "On Venus, a single day is longer than a Venus ____.", "a": "year", "alt": [], "house": ["week", "month"]},
    {"q": "Bananas are very slightly ____.", "a": "radioactive", "alt": [], "house": ["magnetic", "carnivorous"]},
    {"q": "The dot over a lowercase i is called a ____.", "a": "tittle", "alt": [], "house": ["jot", "pip"]},
    {"q": "A baby puffin is called a ____.", "a": "puffling", "alt": [], "house": ["puffkin", "pufflet"]},
    {"q": "Sea otters hold ____ while they sleep so they don't drift apart.", "a": "hands", "alt": ["paws", "hand"], "house": ["seaweed", "tails"]},
    {"q": "The plastic tip at the end of a shoelace is called an ____.", "a": "aglet", "alt": [], "house": ["eyelet", "ferrule"]},
    {"q": "In Switzerland it is illegal to own just one ____.", "a": "guinea pig", "alt": ["guineapig"], "house": ["sock", "cow"]},
    {"q": "The man who designed the Pringles can asked to be buried in ____.", "a": "a pringles can", "alt": ["pringles can", "a pringles tube"], "house": ["a lunchbox", "a bathtub"]},
    {"q": "A shrimp's heart is in its ____.", "a": "head", "alt": [], "house": ["tail", "left leg"]},
    {"q": "Nintendo started out in 1889 making ____.", "a": "playing cards", "alt": ["cards", "card games"], "house": ["umbrellas", "rice cookers"]},
    {"q": "The first thing ever sold on eBay was a broken ____.", "a": "laser pointer", "alt": [], "house": ["toaster", "lava lamp"]},
    {"q": "Butterflies taste with their ____.", "a": "feet", "alt": ["legs", "foot"], "house": ["wings", "antennae"]},
    {"q": "Koala fingerprints are so close to ____ that they can confuse crime scene experts.", "a": "humans", "alt": ["human", "people", "ours"], "house": ["chimps", "gorillas"]},
    {"q": "The Eiffel Tower grows up to 15 cm taller in ____.", "a": "summer", "alt": ["the summer", "hot weather"], "house": ["the rain", "december"]},
    {"q": "An ostrich's eye is bigger than its ____.", "a": "brain", "alt": [], "house": ["beak", "stomach"]},
    {"q": "Before alarm clocks, people paid a 'knocker-upper' to tap on their ____ every morning.", "a": "windows", "alt": ["window"], "house": ["feet", "pots"]},
    {"q": "Peanuts aren't nuts. They are ____.", "a": "legumes", "alt": ["legume", "beans", "a legume"], "house": ["seeds", "roots"]},
    {"q": "Strawberries aren't true berries, but ____ are.", "a": "bananas", "alt": ["banana"], "house": ["cherries", "grapes"]},
    {"q": "The # symbol's proper name is the ____.", "a": "octothorpe", "alt": ["octothorp"], "house": ["crosshatch", "gridlock"]},
    {"q": "Ancient Romans used ____ as mouthwash to whiten their teeth.", "a": "urine", "alt": ["pee", "wee"], "house": ["vinegar", "goat milk"]},
    {"q": "Hot water can sometimes freeze faster than cold. This is called the ____ effect.", "a": "mpemba", "alt": [], "house": ["frostback", "kelvin"]},
    {"q": "Sharks have been around longer than ____.", "a": "trees", "alt": ["tree"], "house": ["dinosaurs", "jellyfish"]},
    {"q": "Under its white fur, a polar bear's skin is ____.", "a": "black", "alt": [], "house": ["pink", "blue"]},
    {"q": "Cleopatra lived closer in time to the ____ than to the building of the Great Pyramid.", "a": "moon landing", "alt": ["moon landings", "first moon landing"], "house": ["first iphone", "invention of pizza"]},
    {"q": "Oxford University is older than the ____ Empire.", "a": "aztec", "alt": ["aztecs"], "house": ["roman", "persian"]},
    {"q": "The tiny pocket on jeans was first made for ____.", "a": "pocket watches", "alt": ["watches", "a pocket watch"], "house": ["matches", "gold coins"]},
    {"q": "In colonial America, lobster was so cheap it was fed to ____.", "a": "prisoners", "alt": ["prisoners", "servants"], "house": ["horses", "babies"]},
    {"q": "Apples float because they are about 25% ____.", "a": "air", "alt": [], "house": ["wax", "sugar"]},
    {"q": "Your stomach grows a whole new lining every few ____.", "a": "days", "alt": [], "house": ["years", "hours"]},
    {"q": "With seahorses, it is the dads who ____.", "a": "give birth", "alt": ["get pregnant", "have the babies"], "house": ["sing", "build nests"]},
    {"q": "Rats make laughing sounds when you ____ them.", "a": "tickle", "alt": ["tickled", "tickle them"], "house": ["feed", "sing to"]},
    {"q": "The largest desert on Earth is ____.", "a": "antarctica", "alt": ["the antarctic"], "house": ["the sahara", "the gobi"]},
    {"q": "A lightning bolt is about five times hotter than the surface of the ____.", "a": "sun", "alt": ["the sun"], "house": ["moon", "earth's core"]},
    {"q": "Goats have ____-shaped pupils.", "a": "rectangle", "alt": ["rectangular", "rectangles", "box", "square"], "house": ["star", "heart"]},
    {"q": "In an experiment, pigeons learned to tell paintings by Picasso from paintings by ____.", "a": "monet", "alt": [], "house": ["van gogh", "a toddler"]},
    {"q": "Before it was a toy, Play-Doh was sold as a cleaner for ____.", "a": "wallpaper", "alt": ["walls"], "house": ["ovens", "car tyres"]},
    {"q": "Nine-banded armadillos almost always give birth to identical ____.", "a": "quadruplets", "alt": ["quads", "four babies"], "house": ["twins", "triplets"]},
    {"q": "In the 1830s, ketchup was sold as ____.", "a": "medicine", "alt": ["a medicine", "a cure"], "house": ["hair dye", "paint"]},
    {"q": "The world's first webcam was pointed at a ____.", "a": "coffee pot", "alt": ["coffee machine", "coffee pot in cambridge"], "house": ["goldfish", "parking spot"]},
    {"q": "Cats can't taste ____ things.", "a": "sweet", "alt": ["sugary"], "house": ["salty", "spicy"]},
    {"q": "Some turtles can breathe through their ____.", "a": "butts", "alt": ["bum", "butt", "bottom", "behind"], "house": ["shells", "ears"]},
    {"q": "A swirling cloud of thousands of ____ is called a murmuration.", "a": "starlings", "alt": ["starling"], "house": ["bats", "bees"]},
    {"q": "One single piece of spaghetti is called a ____.", "a": "spaghetto", "alt": [], "house": ["noodlet", "strand"]},
    {"q": "The first animal to orbit the Earth was a dog called ____.", "a": "laika", "alt": [], "house": ["sputnik", "rex"]},
    {"q": "Dolphins call each other by ____.", "a": "name", "alt": ["names", "their names", "signature whistles"], "house": ["clicking twice", "blowing bubbles"]},
    {"q": "Scotland has more than 400 words for ____.", "a": "snow", "alt": [], "house": ["rain", "sheep"]},
    {"q": "Male lions spend about ____ hours a day resting.", "a": "20", "alt": ["twenty"], "house": ["6", "12"]},
]

# Quick Zap colours (name, hex) - picked to stay readable on a dark phone screen
ZAP_COLORS = [("RED", "#ff3d57"), ("BLUE", "#3d8bff"), ("GREEN", "#3dff7a"), ("YELLOW", "#ffd83d"), ("PINK", "#ff5ad0")]
ZAP_SHAPES = ["star", "circle", "square", "triangle", "heart"]
