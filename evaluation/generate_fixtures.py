"""Generate synthetic evaluation PNGs before running the local OCR benchmark."""
from app.evaluation_dataset import generate_fixtures


if __name__ == "__main__":
    for path in generate_fixtures():
        print(path)
