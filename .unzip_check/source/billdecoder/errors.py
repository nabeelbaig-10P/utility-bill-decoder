"""Typed errors. `user_message` is plain English for end users; `tech_detail` is for judges/logs."""
from __future__ import annotations


class BillDecoderError(Exception):
    retryable = False
    default_user_message = "Something went wrong while reading your bill. Please try again."

    def __init__(self, tech_detail: str = "", user_message: str | None = None) -> None:
        super().__init__(tech_detail)
        self.tech_detail = tech_detail
        self.user_message = user_message or self.default_user_message


class ImageUnreadable(BillDecoderError):
    default_user_message = "We couldn't open this file. Please upload a photo (JPG, PNG or HEIC) of your bill."


class ImageTooSmall(BillDecoderError):
    default_user_message = ("This photo is too small or blurry to read. Please take it again in bright "
                            "light and hold the phone steady.")


class NotAnElectricityBill(BillDecoderError):
    default_user_message = ("This doesn't look like a K-Electric, LESCO or IESCO electricity bill. "
                            "Please check the photo.")


class MissingApiKey(BillDecoderError):
    default_user_message = ("This app isn't fully set up yet. The person who installed it needs to add "
                            "the AI service key (see Help).")


class ModelError(BillDecoderError):
    retryable = True
    default_user_message = "We couldn't reach the reading service just now. Please try again in a minute."


class ModelTimeout(ModelError):
    pass


class RateLimited(BillDecoderError):
    retryable = True
    default_user_message = "The reading service is busy. Please wait a minute and try again."
