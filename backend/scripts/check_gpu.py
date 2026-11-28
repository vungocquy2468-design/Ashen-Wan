import json

from app.rag.embeddings import EmbeddingError, embedding_id, encode, get_model


def main():
    try:
        import torch

        if not torch.cuda.is_available():
            raise EmbeddingError("CUDA unavailable; check NVIDIA driver/Docker GPU access or use make index / make backend")
        vector = encode(["Fire Keeper"], query=True)[0]
        print(json.dumps({
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
            "device": str(get_model().device),
            "dimensions": len(vector),
            "embedding_id": embedding_id(),
        }, indent=2))
    except EmbeddingError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
