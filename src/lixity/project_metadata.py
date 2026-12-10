"""Validation shared by project-owned metadata fields."""

def validate_metadata_text(value: object, label: str, maximum: int, *, multiline: bool = False) -> str:
    """Validate literal project text without rewriting spelling or inner spaces."""
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{label} must contain valid Unicode characters") from exc
    if multiline:
        value = value.replace("\r\n", "\n")
    if any((ord(char) < 32 and not (char == "\n" and multiline))
           or 127 <= ord(char) <= 159 or char in "\u2028\u2029" for char in value):
        message = "contains unsupported control characters" if multiline else "must not contain controls or line separators"
        raise ValueError(f"{label} {message}")
    value = value.strip()
    if len(value) > maximum:
        raise ValueError(f"{label} must be at most {maximum} characters")
    return value
