import unittest
from unittest.mock import patch

import cv2
import numpy as np

from ai_image_check import MAX_UPLOAD_BYTES, check_upload, decode_image, predict_image


class _Input:
    name = "pixel_values"


class _FakeSession:
    def __init__(self, logits):
        self.logits = np.asarray([logits], dtype=np.float32)
        self.input = _Input()
        self.feed = None

    def get_inputs(self):
        return [self.input]

    def run(self, _outputs, feed):
        self.feed = feed
        return [self.logits]


def jpeg_bytes():
    ok, data = cv2.imencode(".jpg", np.full((24, 32, 3), 127, dtype=np.uint8))
    assert ok
    return data.tobytes()


class AIImageCheckTests(unittest.TestCase):
    def test_valid_jpeg_decodes(self):
        image = decode_image(jpeg_bytes(), "image/jpeg")
        self.assertEqual(image.shape, (24, 32, 3))

    def test_rejects_wrong_content_type_and_unreadable_image(self):
        with self.assertRaisesRegex(ValueError, "JPEG, PNG, or WEBP"):
            decode_image(jpeg_bytes(), "application/octet-stream")
        with self.assertRaisesRegex(ValueError, "not a valid image"):
            decode_image(b"not an image", "image/png")

    def test_rejects_oversized_upload(self):
        with self.assertRaisesRegex(ValueError, "10 MB"):
            decode_image(b"x" * (MAX_UPLOAD_BYTES + 1), "image/jpeg")

    def test_returns_model_ai_score_and_high_confidence_ai_label(self):
        image = decode_image(jpeg_bytes(), "image/jpeg")
        session = _FakeSession([3.0, 0.0])
        result = predict_image(image, session=session)
        self.assertEqual(result["label"], "AI-generated")
        self.assertGreater(result["ai_probability"], 0.9)
        self.assertEqual(result["confidence"], result["ai_probability"])
        self.assertEqual(session.feed["pixel_values"].shape, (1, 3, 224, 224))

    def test_uncertain_band_is_not_forced_into_yes_or_no(self):
        image = decode_image(jpeg_bytes(), "image/jpeg")
        result = predict_image(image, session=_FakeSession([0.2, 0.0]))
        self.assertEqual(result["label"], "Uncertain")
        self.assertGreater(result["confidence"], 0.5)

    def test_real_label_and_model_caveat(self):
        image = decode_image(jpeg_bytes(), "image/jpeg")
        result = predict_image(image, session=_FakeSession([-3.0, 0.0]))
        self.assertEqual(result["label"], "Likely real")
        self.assertIn("not proof", result["caveat"])

    @patch("ai_image_check.predict_image", return_value={"label": "Uncertain"})
    def test_check_upload_decodes_then_calls_detector(self, predict):
        result = check_upload(jpeg_bytes(), "image/jpeg")
        self.assertEqual(result, {"label": "Uncertain"})
        predict.assert_called_once()


if __name__ == "__main__":
    unittest.main()
