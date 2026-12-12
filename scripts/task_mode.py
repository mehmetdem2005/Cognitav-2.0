"""Shared output contract for generation, render and review."""
import re
import sys


def mode(task):
    text = task.casefold()
    if re.search(r"\b(video\w*|animasyon\w*|animation\w*|mp4)\b", text):
        return "video"
    if any(marker in text for marker in (
        "game-ready asset", "game ready asset", "game_asset.glb", "output/basecolor.png",
        "tek birleşik mesh", "tek birleştirilmiş mesh", "açık dünya oyunu için",
        "oyun varlığı", "oyun modeli", "açık dünya için",
    )):
        return "asset"
    return "still"


if __name__ == "__main__":
    print(mode(sys.argv[1]))
