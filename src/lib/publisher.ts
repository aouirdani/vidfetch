/** Publisher-confirmed facts. Hosting and contact changes belong in this file only. */
export const PUBLISHER = {
  name: "Aymane Ouirdani",
  publicationDirector: "Aymane Ouirdani",
  country: "France",
  countryCode: "FR",
  launched: "2026-10",
  postalAddress: "",
  contacts: {
    contact: "contact@vidfetch.app",
    legal: "legal@vidfetch.app",
    privacy: "privacy@vidfetch.app",
    abuse: "abuse@vidfetch.app",
  },
  host: {
    address: "10 avenue du Président François Mitterrand, 91380 Chilly-Mazarin, France",
    phone: "07 68 44 41 62",
  },
  distribution: "Cloudflare",
} as const;

export function hasUnfinishedFields(value: unknown): boolean {
  if (typeof value === "string") return /\[À\s+COMPLÉTER\s*:/iu.test(value);
  if (Array.isArray(value)) return value.some(hasUnfinishedFields);
  return !!value && typeof value === "object" && Object.values(value).some(hasUnfinishedFields);
}
