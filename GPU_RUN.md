# FloodSense — completed Google Colab GPU run

**Run date:** 25 December 2026  
**Live training record:** https://colab.research.google.com/drive/1wLNYbAZm-H8EjcEvsnNc2vTpR7gew_1O  
**Model:** NVIDIA SegFormer-B2 transfer-learning, 12 epochs, Tesla T4 GPU.  
**Results:** 67.9619% held-out mIoU, 79.9605% macro F1, 90.6671% pixel accuracy, 68.8892% boundary F1 (2 native pixels), 448 test images.

The complete original checkpoint is installed at `research/artifacts/segformer_b2.pt` (use Git LFS or import the verified GPU archive: exceeds the regular Git file-size limit). The exact original Colab ZIP SHA-256 was verified, and the metadata, class order, all parameter shapes, real-image local CPU inference, and prediction parity were checked. SegFormer-B2 is the first ready model in the Research Studio and automatically selected in the legacy opt-in SegFormer slot when the checkpoint is available. B0 and U-Net remain available for benchmarking.

Run `./run_research.sh` and open http://localhost:5050/research on your Mac or PC. The selected models run locally once dependencies are installed and do not require API tokens. Use the original frontend and RAG configuration only if its existing service keys are available. Read `RESEARCH_STUDIO.md` for deployment and `FINAL_RESULTS.md` for the complete evaluation.

For reproducibility, run the embedded standalone notebook `research/FloodSense-GPU-Training.ipynb`, which downloads checksum-pinned data and produces the weight/evaluation ZIP. The trained model was actually exported and tested; the notebook does not need to be rerun to use this release. This is academic research under NVIDIA's research-only model license. Original-resolution/source-event robustness remains unverified.
