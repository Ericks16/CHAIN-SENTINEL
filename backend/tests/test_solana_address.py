import pytest

from app.core.errors import InvalidAddressError
from app.core.solana import validate_solana_address

VALID = "8J69rbLTzWWgUJziFY8jeu5tDwEPBwUz4pKBMr5rpump"
WRAPPED_SOL = "So11111111111111111111111111111111111111112"
SYSTEM_PROGRAM = "11111111111111111111111111111111"


@pytest.mark.parametrize("address", [VALID, WRAPPED_SOL, SYSTEM_PROGRAM])
def test_valid_addresses(address: str) -> None:
    assert validate_solana_address(address) == address


def test_trims_whitespace() -> None:
    assert validate_solana_address(f"  {VALID}\n") == VALID


@pytest.mark.parametrize(
    "address",
    [
        "",
        "short",
        "0x" + "a" * 40,  # EVM address
        VALID + "0",  # '0' is not base58
        "O" * 44,  # 'O' is not base58
        "l" * 40,  # 'l' is not base58
        "z" * 44,  # valid alphabet, decodes to more than 32 bytes
    ],
)
def test_invalid_addresses(address: str) -> None:
    with pytest.raises(InvalidAddressError):
        validate_solana_address(address)
