"""Exception hierarchy for the sprite-unsheet package."""


class SpriteUnsheetError(Exception):
    """Base error for the sprite-unsheet package."""


class SliceError(SpriteUnsheetError):
    """Raised when cell slicing fails."""


class MaskError(SpriteUnsheetError):
    """Raised when alpha-mask construction fails."""


class OCRError(SpriteUnsheetError):
    """Raised when OCR setup or invocation fails."""


class ManifestError(SpriteUnsheetError):
    """Raised when manifest assembly or serialization fails."""
