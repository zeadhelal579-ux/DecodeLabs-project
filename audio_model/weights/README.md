Optional YAMNet pretrained model used for the companion experiment. The original V2 boosted model is in runs/audio_model/v2. Restore this external weight with the source URL already specified by yamnet.py:

```bash
curl -fL https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/1/yamnet.tflite -o audio_model/weights/yamnet.tflite
```

SHA-256: `4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf`
