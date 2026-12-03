from app.core.errors import InvalidAddressError

_BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_BASE58_INDEX = {char: index for index, char in enumerate(_BASE58_ALPHABET)}
_PUBKEY_LENGTH_BYTES = 32


def _decode_base58(value: str) -> bytes:
    number = 0
    for char in value:
        number = number * 58 + _BASE58_INDEX[char]
    decoded = number.to_bytes((number.bit_length() + 7) // 8, "big")
    leading_zeros = len(value) - len(value.lstrip("1"))
    return b"\x00" * leading_zeros + decoded


def decode_solana_address(address: str) -> bytes:
    """The 32 public-key bytes of an already validated address."""
    return _decode_base58(address)


def validate_solana_address(raw: str) -> str:
    """Return the trimmed address if it is a valid base58-encoded 32-byte Solana public key."""
    address = raw.strip()
    if not 32 <= len(address) <= 44:
        raise InvalidAddressError("A Solana address must be between 32 and 44 characters long.")
    if any(char not in _BASE58_INDEX for char in address):
        raise InvalidAddressError("The address contains characters that are not valid base58.")
    if len(_decode_base58(address)) != _PUBKEY_LENGTH_BYTES:
        raise InvalidAddressError("The address does not decode to a 32-byte Solana public key.")
    return address
