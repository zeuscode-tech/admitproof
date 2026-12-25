/** Presentation only: transport observations never upgrade admissions facts. */
type Check = Record<string, unknown>;
const asRecord = (value: unknown): Check => value && typeof value === "object" && !Array.isArray(value) ? value as Check : {};
const isoTime = (value: unknown) =>
  typeof value === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : null;
const positiveInt = (value: unknown) => typeof value === "number" && Number.isSafeInteger(value) && value > 0;
const http = (value: unknown) => typeof value === "number" && Number.isInteger(value) && value >= 100 && value <= 599 ? "HTTP " + value : null;
const labels: Record<string,string> = {
  first_observation: "Page observed", new_snapshot: "Page observed",
  unchanged_bytes: "Page bytes unchanged", changed_bytes: "Page bytes changed",
  network_disabled: "Live checks disabled",
  network_unavailable: "Network unavailable",
  time_budget_exhausted: "Time budget exhausted",
  dns_unavailable: "DNS unavailable",
  tls_unverified: "TLS verification failed",
  robots_unavailable: "Robots policy unavailable",
  robots_disallowed: "Robots policy disallows access",
  robots_rate_limit_requires_operator: "Robots policy requires slower access",
  robots_unreadable: "Robots policy unreadable",
  robots_too_complex: "Robots policy not processed",
  redirect_not_followed: "Redirect not followed",
  http_non_200: "Non-success HTTP response",
  unsupported_media: "Unsupported response type",
  unsupported_encoding: "Unsupported response encoding",
  body_too_large_or_invalid: "Response exceeds safe limits",
  free_fetch_quota_exhausted: "Free fetch limit reached",
  transport_failed: "Transport failed",
  non_public_address: "Public address check failed",
};
const phaseLabels: Record<string,string> = {
  robots:"Robots policy", page:"Page fetch", transport:"Transport", parse:"Content parser",
  policy:"Local access policy", cache:"Shared cache", budget:"Job budget",
  single_flight:"Shared request", singleflight:"Shared request", registry:"Source registry",
  extraction:"Content parser", source_policy:"Local access policy", shared_wait:"Shared request",
};
export function sourceCheckSummary(value: unknown) {
  const check=asRecord(value), diagnostic=asRecord(check.diagnostic);
  const status=typeof check.status === "string" ? check.status : "";
  const observed=typeof check.snapshot_id === "string" && /^s_[a-f0-9]{32}$/.test(check.snapshot_id);
  const when=isoTime(check.checked_at);
  const cache=check.cache_hit===true;
  const phase=typeof diagnostic.phase==="string" && Object.hasOwn(phaseLabels,diagnostic.phase) ? phaseLabels[diagnostic.phase] : undefined;
  const code=http(diagnostic.http_status) ?? http(check.http_status);
  const elapsed=typeof diagnostic.elapsed_ms==="number" && Number.isSafeInteger(diagnostic.elapsed_ms) && diagnostic.elapsed_ms>=0 && diagnostic.elapsed_ms<=3600000 ? (cache?"Original check: ":"Check duration: ")+(diagnostic.elapsed_ms/1000).toFixed(2)+" s" : null;
  const reason=diagnostic.reason==="job_deadline"?"Job deadline reached":diagnostic.reason==="request_timeout"?"Request timed out":diagnostic.reason==="shared_wait_deadline"?"Shared request wait ended":null;
  const robotsTime=isoTime(diagnostic.robots_checked_at);
  const robotsReuse=diagnostic.robots_cache_hit===true ? "Reused robots check"+(robotsTime?" from "+robotsTime:"") : null;
  const details=[phase, code, reason, robotsReuse, typeof check.attempts==="number" && Number.isSafeInteger(check.attempts) && check.attempts>=0 ? `${check.attempts} page ${check.attempts===1?"attempt":"attempts"}` : null,elapsed].filter(Boolean) as string[];
  const previous=isoTime(check.previous_checked_at);
  const review=check.requires_review_after_change===true || status==="changed_bytes";
  return {
    label: Object.hasOwn(labels,status) ? labels[status] : (observed ? "Page observed" : "Source not confirmed"),
    checked: when ? (cache?"Cached check from ":"Check recorded at ")+when : "Observation time not recorded",
    detail: details.join(" · "),
    version: observed && positiveInt(check.version) ? "Snapshot version: "+check.version : null,
    previous: !observed && previous ? "Earlier observation: "+previous+(positiveInt(check.previous_version)?" · version "+check.previous_version:"")+". Not a current check." : null,
    explanation: review ? "Page content requires human review. No approved facts were automatically changed." :
      observed ? "Page bytes were observed, not verified admission requirements. Factual freshness was not assessed." :
      "No current page snapshot. Published requirements remain unconfirmed by this check.",
  };
}
