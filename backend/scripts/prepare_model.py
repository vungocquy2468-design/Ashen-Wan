"""Warm the CPU model cache without connecting to PostgreSQL or Qdrant."""

from app.rag.embeddings import EmbeddingError, get_model


def main() -> None:
    try:
        get_model()
    except EmbeddingError as error:
        # A configuration mismatch cannot be fixed by downloading the same weights.
        if error.__cause__ is None:
            raise
        print("Cannot load cached model. Trying download...")
        get_model(allow_download=True)
    print("Model ready")


if __name__ == "__main__":
    main()
