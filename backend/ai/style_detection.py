"""Rule-based style suggestion from category, colour and pattern. Always a suggestion."""
DEFAULT = {"shirt": "semiformal", "tshirt": "casual", "top": "casual", "jeans": "casual",
           "trousers": "formal", "pants": "semiformal", "shorts": "casual", "skirt": "semiformal",
           "dress": "partywear", "jacket": "semiformal", "coat": "formal", "shoes": "casual",
           "accessory": "casual", "blouse": "ethnic", "kurti": "ethnic", "kurta": "ethnic", "salwar": "ethnic",
           "saree": "ethnic", "lehenga": "ethnic", "dupatta": "ethnic", "sherwani": "ethnic", "palazzo": "casual",
           "leggings": "casual", "pyjama": "casual", "gown": "partywear", "suit": "formal", "kurta_set": "ethnic",
           "polo": "casual", "hoodie": "streetwear", "dhoti": "ethnic", "blazer": "formal", "nehru_jacket": "ethnic",
           "anarkali": "ethnic", "jumpsuit": "partywear", "coord_set": "casual"}
FORMALITY = {"sportswear": 1.0, "streetwear": 1.8, "casual": 2.0, "semiformal": 3.5,
             "ethnic": 4.0, "partywear": 4.0, "formal": 5.0}


def detect_style(category, pattern, dominant_name, textured=False):
    style = DEFAULT.get(category, "casual")
    if category == "shirt" and (textured or pattern in ("checks", "printed", "floral")):
        style = "casual"
    if category == "shoes" and dominant_name in ("black", "brown"):
        style = "formal"
    return style, 0.4


def formality_label(style):
    return "formal" if FORMALITY.get(style, 2) >= 3.5 else "casual"