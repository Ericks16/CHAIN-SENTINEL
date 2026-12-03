const BASE58_ADDRESS = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

/**
 * Quick format check for instant feedback only. The backend is the authority: it also verifies
 * that the address decodes to a 32-byte public key.
 */
export function looksLikeSolanaAddress(value: string): boolean {
  return BASE58_ADDRESS.test(value.trim());
}
