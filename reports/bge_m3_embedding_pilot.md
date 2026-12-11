# BGE-M3 pilot (100 chunks)

- Model: `BAAI/bge-m3`, FlagEmbedding 1.4.2; PyTorch 2.10.0+cu128, CUDA 12.8, NVIDIA GeForce RTX 2050.
- Output: 100 vectors, dimension 1024; batch size 1; inference group 8.
- Time: 8.19s (12.21 chunks/s).
- Peak GPU allocation/reservation: 1109 / 1136 MiB; CUDA OOM: no.
- Pilot vectors were validated and discarded; no database rows were changed.
