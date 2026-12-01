# Third-party model notices

The AI Photo Check uses the pinned SigLIP AI-vs-human ONNX export documented
by [LocalLens](https://github.com/sah-ban/LocalLens). The model is hosted at
[Hugging Face](https://huggingface.co/Skarn55/ai_detection) and is identified
by revision `6be09e76c75bc31b82fca83c0ad6ad7153e78c97` and SHA-256
`833aca871660f97422cab0fbd365c36fd2b1226e97c30ca31c95a08391e64124`.
The LocalLens project reports the model weights under Apache-2.0. Its source
code is MIT-licensed. This project downloads the model at first use and
verifies the pinned size and digest; it does not redistribute the model file.

The classifier's score is a model output, not a calibrated guarantee that an
image is authentic or AI-generated. Results should be treated as one review
signal, especially for edited, compressed, or unfamiliar images.
