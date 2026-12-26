// A free hosted API can be asleep when a user opens the workspace.
// Share an in-flight readiness check rather than send uploads to a cold server.
const READY_TTL_MS = 30_000;
const STARTUP_TIMEOUT_MS = 150_000;
const PROBE_TIMEOUT_MS = 90_000;
const PROBE_INTERVAL_MS = 2_000;

export class BackendReadiness {
  private pending: Promise<void> | null = null;
  private readyAt = 0;

  constructor(
    private readonly baseUrl: string,
    private readonly fetcher: typeof fetch = (...args) => fetch(...args),
    private readonly now = Date.now,
    private readonly pause = (ms: number) => new Promise<void>(resolve => setTimeout(resolve, ms)),
  ) {}

  invalidate(): void {
    this.readyAt = 0;
  }

  ensureReady(): Promise<void> {
    if (this.readyAt && this.now() - this.readyAt < READY_TTL_MS) return Promise.resolve();
    if (this.pending) return this.pending;
    this.pending = this.waitForServer().finally(() => { this.pending = null; });
    return this.pending;
  }

  private async waitForServer(): Promise<void> {
    const deadline = this.now() + STARTUP_TIMEOUT_MS;
    while (this.now() < deadline) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), Math.min(PROBE_TIMEOUT_MS, deadline - this.now()));
      try {
        const response = await this.fetcher(`${this.baseUrl}/healthz`, {
          signal: controller.signal,
          cache: 'no-store',
        });
        // A hosting provider's startup page is not a healthy API.
        if (response.ok && (await response.json())?.status === 'ok') {
          this.readyAt = this.now();
          return;
        }
      } catch {
        // Cold starts, temporary network failures and startup HTML are retryable.
      } finally {
        clearTimeout(timer);
      }
      const remaining = deadline - this.now();
      if (remaining > 0) await this.pause(Math.min(PROBE_INTERVAL_MS, remaining));
    }
    throw new Error('The AI server is still unavailable after 150 seconds. Retry analysis to reconnect; your image and question are retained.');
  }
}
