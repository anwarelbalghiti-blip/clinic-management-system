"""Shared French request normalization, independent of clinical data access."""
import re


def normalize_request(message):
    text = message.strip()
    text = text.replace("’", "'")
    text = re.sub(r"[?!.,;:]+$", "", text, flags=re.I).strip()
    # Remove conversational wrappers, keeping the actual request and names intact.
    text = re.sub(r"^(?:(?:bonjour|bonsoir|salut|hello|hi|hey)[, !]+)+", "", text, flags=re.I)
    text = re.sub(r"^(?:est ce que |est-ce que )?(?:vous pouvez|tu peux|pouvez[- ]vous|peux[- ]tu)\s+", "", text, flags=re.I)
    text = re.sub(r"^(?:je voudrais|je souhaite|j'aimerais|j aimerais)\s+", "", text, flags=re.I)
    text = re.sub(r"\s+(?:s'il vous plait|s il vous plait|s'il te plait|svp|stp|merci)$", "", text, flags=re.I)
    return text.strip()
