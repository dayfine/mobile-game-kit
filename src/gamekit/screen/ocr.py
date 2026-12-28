"""Text on screen, through Apple's Vision framework."""
from dataclasses import dataclass

import cv2
import Vision
from Foundation import NSData


@dataclass
class Text:
    text: str
    x: int  # centre, in frame pixels
    y: int
    w: int
    h: int
    conf: float


LANGUAGES = ["en-US"]


def read(frame, scale=0.5, languages=None):
    H, W = frame.shape[:2]
    small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".bmp", small)
    data = buf.tobytes()
    handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(
        NSData.dataWithBytes_length_(data, len(data)), None)
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    req.setRecognitionLanguages_(languages or LANGUAGES)
    req.setUsesLanguageCorrection_(False)
    ok, err = handler.performRequests_error_([req], None)
    if not ok:
        raise RuntimeError(f"OCR failed: {err}")
    out = []
    for obs in req.results() or []:
        cand = obs.topCandidates_(1)[0]
        b = obs.boundingBox()  # normalised, origin bottom-left
        out.append(Text(
            cand.string(),
            int((b.origin.x + b.size.width / 2) * W),
            int((1 - b.origin.y - b.size.height / 2) * H),
            int(b.size.width * W), int(b.size.height * H), float(cand.confidence())))
    return out
