# ===================================================================================
# GAME DATA CONSTANTS & DB
# ===================================================================================

STAT_KEYS = ["Strength", "Agility", "Intellect", "Vitality", "Attack", "Defence", "Stamina", "Charisma"]

SPECIES_BONUS_MAP = {
    1: ["Stamina"],  # Human
    2: ["Attack"],   # Gunterian
    3: ["Intellect"],# Eldor Hathian
    4: ["Strength"], # Cycladian
    5: ["Charisma"], # Fae
    6: ["Vitality"], # Craggite
    7: ["Attack"],   # Klergish
    8: ["Agility"],  # Hallian
    9: ["Strength"], # Glamourzon
    10: ["Defence"], # Undead
    11: ["Strength"],# Yeren
    12: ["Defence"], # Golem
    13: ["Vitality"],# Floralisk
    14: ["Charisma"],# Sagan Blob
    15: ["Agility"], # Haxxapod
    16: ["Intellect", "Strength"], # Automaton
}

CLASS_BONUS_MAP = {
    "BARD": ["Charisma", "Agility"], "KNIGHT": ["Defence", "Vitality"], "PRIEST": ["Stamina", "Intellect"],
    "ROGUE": ["Agility", "Attack"], "WARRIOR": ["Strength", "Attack"], "WIZARD": ["Attack", "Intellect"],
    "PARAGON": ["Strength", "Intellect"], "CONSTRUCT": ["Strength", "Intellect"]
}

BLUEPRINTS = {
    0: "None",
    109: "Strength +5", 119: "Vitality +5", 129: "Charisma +5", 139: "Intellect +5",
    149: "Agility +5", 159: "Stamina +5", 169: "Attack +5", 179: "Defence +5"
}

RUNES = {
    0: "None",
    132: "PHYSICAL_8 (64 Dmg)", 135: "SONIC_8 (64 Dmg)", 138: "FIRE_8 (64% Proc Chance)",
    141: "FROST_8 (64% Proc Chance)", 144: "LIGHTNING_8 (64% Proc Chance)", 147: "POISON_8 (64% Proc Chance)"
}

ALL_SKILLS_LIST = {
    1001: "BARBARIAN_STORM", 1002: "MIGHTY_SMASH", 1003: "CHARGE",
    1005: "THROW_WEAPON", 1006: "PHALANX", 1007: "PSYCHE_UP", 1008: "SUNDER_ARMOUR",
    1009: "ULTRA_SMASH", 1010: "COLOSSUS", 1011: "GALE", 1012: "TELEPORT",
    1013: "COMMAND", 1014: "SHIELD_BLOCK", 1015: "LITTLE_FAT_KID", 1016: "BOUNDLESS_ENERGY",
    1017: "SWIFT_SANDALS", 1018: "ESSENCE_SHIELD", 1019: "TAUNT", 1020: "BOAST",
    1021: "PROVOKE", 1022: "INTIMIDATE", 1023: "I_AM_FARTACUS", 1024: "POWER_CHORD",
    1025: "WAIL", 1026: "SOLO", 1027: "SHRED", 1028: "REQUIEM_OF_STORMS",
    1029: "SHOVE", 1030: "GRAPPLE", 1032: "FROST_BOLT_1",
    1033: "FIRE_BALL_1", 1034: "LIGHTNING_BOLT_1", 1035: "POISON_CLOUD_1", 1036: "DEATH_BOLT_1",
    1037: "FROST_BOLT_2", 1038: "FIRE_BALL_2", 1039: "LIGHTNING_BOLT_2", 1040: "POISON_CLOUD_2",
    1041: "DEATH_BOLT_2", 1042: "FROST_BOLT_3", 1043: "FIRE_BALL_3", 1044: "LIGHTNING_BOLT_3",
    1045: "POISON_CLOUD_3", 1046: "DEATH_BOLT_3", 1047: "FROST_BOLT_4", 1048: "FIRE_BALL_4",
    1049: "LIGHTNING_BOLT_4", 1050: "POISON_CLOUD_4", 1051: "DEATH_BOLT_4", 1052: "FROST_BOLT_5",
    1053: "FIRE_BALL_5", 1054: "LIGHTNING_BOLT_5", 1055: "POISON_CLOUD_5", 1056: "DEATH_BOLT_5",
    1057: "HEX", 1058: "SLUGGISH", 1059: "NULLIFY", 1060: "STUPIFY",
    1061: "REPUGNUS", 1062: "SUPRAGENIUS", 1063: "GREAT_AURA", 1064: "MOLTEN_DEATH",
    1065: "GHOST_STRIKE", 1066: "LETHARGY", 1067: "ATTACK_LEGS", 1068: "ATTACK_ARMS",
    1069: "ATTACK_TORSO", 1070: "ATTACK_HEAD", 1071: "FART", 1072: "BURP",
    1073: "REAPERS_BARGAIN", 1074: "HAMSTRING", 1075: "TRUE_SHOT", 1076: "SUPPRESSIVE_FIRE",
    1077: "DAZING_SHOT", 1078: "EAGLE_TALON", 1079: "HEART_PIERCE", 1080: "HEAVENLY_LIGHT"
}

GEAR_DB = {
    # Head
    1148: {"name": "Helmet", "slot": "Head", "2h": False},
    # Chest (Body)
    2027: {"name": "Breastplate", "slot": "Torso", "2h": False},
    # Legs
    3027: {"name": "Leg Guards", "slot": "Legs", "2h": False},
    # Shoulders
    4027: {"name": "Shoulder Guards", "slot": "Shoulders", "2h": False},
    # Hands (Gauntlets)
    5027: {"name": "Gauntlets", "slot": "Gauntlets", "2h": False},
    # Feet
    6027: {"name": "Boots", "slot": "Feet", "2h": False},
    # Cape (Back)
    8026: {"name": "Cape", "slot": "Cape", "2h": False},
    # Shield (OffHand) - Note: Shield is 7024
    7027: {"name": "Shield", "slot": "OffHand", "2h": False},
    # Weapons
    10709: {"name": "Sword (1H)", "slot": "Weapon", "2h": False},
    10707: {"name": "Sword (2H)", "slot": "Weapon", "2h": True},
    10703: {"name": "Axe (1H)", "slot": "Weapon", "2h": False},
    10110: {"name": "Axe (2H)", "slot": "Weapon", "2h": True},
    10725: {"name": "Polearm (2H)", "slot": "Weapon", "2h": True},
    10701: {"name": "Club (1H)", "slot": "Weapon", "2h": False},
    10314: {"name": "Club (2H)", "slot": "Weapon", "2h": True},
    10705: {"name": "Bow (2H)", "slot": "Weapon", "2h": True},
    10708: {"name": "Gun (2H)", "slot": "Weapon", "2h": True},
    10606: {"name": "Sonic (2H)", "slot": "Weapon", "2h": True}
}
