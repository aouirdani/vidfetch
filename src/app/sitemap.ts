import {toolPageUpdated} from "@/local-tools/catalogue";
import type { MetadataRoute } from "next";
import { sitePages, languageAlternates } from "@/lib/site-pages";
import { guides, availableGuides, type Guide } from "@/lib/guides";
import { articlePath } from "@/i18n/config";
import reviewedReplacements from "../../content/reviewed-guide-replacements.json";
import { CONTENT_UPDATED, SITE } from "@/lib/seo";
import { platformPageUpdated } from "@/lib/platform-pages";
import { homeCopy } from "@/lib/home-copy";
import { TRUST_UPDATED } from "@/lib/trust-pages";
export const dynamic = "force-static";

const reviewedSitemapEntries: Readonly<Record<string, { sitemapLastModified: string }>> = reviewedReplacements;

function guideSitemapDate(guide: Guide) {
  // Retain the published XML date on the approved replacements.
  return reviewedSitemapEntries[articlePath(guide.locale, guide.slug)]?.sitemapLastModified ?? guide.updated;
}

export default function sitemap(): MetadataRoute.Sitemap {
  return sitePages().filter(p => p.indexable).map(page => {
    const identity = page.identity;
    // Each page's own last substantial change: a guide's date, an approved platform page's copy date, the home copy's
    // date (homeCopy), otherwise the shared content date of the legal pages.
    const updated = identity.kind === "local-tool" ? toolPageUpdated(page.locale,identity.id) : (identity.kind === "legal" || identity.kind === "trust") ? TRUST_UPDATED : identity.kind === "guide" ? guideSitemapDate(guides(page.locale).find(g => g.id === identity.id)!)
      : identity.kind === "blog" ? availableGuides(page.locale).map(guideSitemapDate).sort().at(-1) ?? CONTENT_UPDATED : identity.kind === "platform" ? platformPageUpdated(identity.id, page.locale) ?? CONTENT_UPDATED : identity.kind === "home" ? homeCopy(page.locale).updated : CONTENT_UPDATED;
    return { url: new URL(page.path, SITE.url).href, lastModified: new Date(updated), changeFrequency: "monthly" as const, priority: identity.kind === "home" ? 1 : 0.6, alternates: { languages: languageAlternates(page) } };
  });
}
