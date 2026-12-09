/**
 * Facts shown on the Privacy, Terms and Refund pages. REVIEW BEFORE LAUNCH: replace every value marked
 * TODO with your real details. They must match what you enter in Dodo Payments' verification form.
 */
export const LEGAL = {
  /** Who runs FrameNote: your full legal name (sole proprietor) or registered business name. TODO */
  operator: "FrameNote",
  /** Public inbox for privacy, refund and support requests. TODO: use an address on your own domain. */
  contactEmail: "support@framenote.app",
  /** Country whose law applies to the Terms. TODO: confirm. */
  country: "India",
  /** Date these documents take effect; update whenever you change them. */
  effectiveDate: "December 9, 2026",
  /** Days after the first Solo Pro payment in which a full refund can be requested. */
  refundWindowDays: 7,
} as const;

export const LEGAL_LINKS = [
  { href: "/terms", label: "Terms of Service" },
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/refund-policy", label: "Refund & Cancellation" },
] as const;
