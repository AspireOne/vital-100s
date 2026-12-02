/* oxlint-disable no-console */

/**
 * Logger
 *
 * A drop-in replacement for console.log with context support and optional
 * browser-console coloring for known contexts.
 *
 * ## Basic Usage
 * ```typescript
 * logger.log('App started');           // [22:30:15.3] App started
 * logger.error('Failed to load', err); // [22:30:15.3] Failed to load <error>
 * ```
 *
 * ## Context Usage (Recommended for Modules/Services)
 * ```typescript
 * // At the top of your service/component file
 * const log = logger.withContext('Scheduler');
 *
 * // Later in the file
 * log.info('Decision made');    // [22:30:15.3][Scheduler] Decision made
 * log.error('Failed', err);     // [22:30:15.3][Scheduler] Failed <error>
 * ```
 *
 * ## When to Use Context
 * - ✅ Services (e.g., 'Session', 'Events', 'API')
 * - ✅ Complex components with significant logging
 * - ✅ Stateful flows where multiple log lines belong together
 * - ❌ Simple utility functions (just use `logger` directly)
 * - ❌ One-off debug statements (context adds unnecessary noise)
 *
 * ## Nested Contexts (Advanced)
 * ```typescript
 * const log = logger.withContext('Session').withContext('API');
 * log.info('>> POST /api/session');
 * log.info('<< 200 POST /api/session');
 * ```
 *
 * Known contexts get autocomplete through `withContext()` and can color the
 * whole browser-console output. Arbitrary strings are still valid contexts.
 * When multiple known contexts are present, the last known context added via
 * `withContext()` determines the color.
 */

const BASE_PREFIX = "";
const NEUTRAL_PREFIX_STYLE = "color: #bfbfbf";
const DEFAULT_MESSAGE_STYLE = "";

const KNOWN_LOG_CONTEXTS = {
  API: { style: "color: #22d3ee" },
  Events: { style: "color: #10b981" },
  Session: { style: "color: #a68b5b" },
} as const;

type KnownLogContext = keyof typeof KNOWN_LOG_CONTEXTS;
type LogContext = KnownLogContext | (string & {});

function isKnownLogContext(context: string): context is KnownLogContext {
  return context in KNOWN_LOG_CONTEXTS;
}

function escapeConsoleFormatString(text: string): string {
  return text.replaceAll("%", "%%");
}

/**
 * Get current timestamp in hh:mm:ss.m format (1 decimal for tenths of a second)
 */
function getTimestamp(): string {
  const now = new Date();
  const hours = now.getHours().toString().padStart(2, "0");
  const minutes = now.getMinutes().toString().padStart(2, "0");
  const seconds = now.getSeconds().toString().padStart(2, "0");
  const tenths = Math.floor(now.getMilliseconds() / 100);
  return `${hours}:${minutes}:${seconds}.${tenths}`;
}

class Logger {
  private contexts: string[] = [];

  /**
   * Create a new logger instance with an additional context.
   * This is the recommended way to namespace logs for modules/services.
   *
   * Known contexts get autocomplete and can trigger browser-console coloring,
   * while arbitrary strings remain valid for one-off or deeper nested context.
   *
   * @param context - The context name (e.g., 'Session', 'Events', 'API')
   * @returns A new Logger instance with the context added
   *
   * @example
   * ```typescript
   * // In schedulerService.ts
   * const log = logger.withContext('Scheduler');
   * log.info('Planning transition');  // [22:30:15.3][Scheduler] Planning transition
   *
   * // In authApi.ts
   * const requestLog = logger.withContext('Session').withContext('API');
   * requestLog.info('>> POST /api/session');
   * ```
   */
  withContext(context: LogContext): Logger {
    const child = new Logger();
    child.contexts = [...this.contexts, context];
    return child;
  }

  /**
   * Resolve the active known context for styling.
   * The most recently added known context wins so deeper nested contexts can
   * override broader ones without any separate priority config.
   */
  private getActiveKnownContext(): KnownLogContext | null {
    for (let index = this.contexts.length - 1; index >= 0; index -= 1) {
      const context = this.contexts[index];

      if (context != null && isKnownLogContext(context)) {
        return context;
      }
    }

    return null;
  }

  /**
   * Build the styled console format with %c directives.
   *
   * Unknown-only logs keep the neutral gray-prefix styling. When at least one
   * known context is present, the full output uses that context's style.
   */
  private buildConsoleFormat(): { text: string; styles: string[] } {
    const activeKnownContext = this.getActiveKnownContext();
    const contextPrefixes = this.contexts.map((context) => `%c[${context}]`).join("");
    const text = `%c[${getTimestamp()}]%c${BASE_PREFIX}${contextPrefixes}%c`;

    if (activeKnownContext == null) {
      return {
        text,
        styles: [
          NEUTRAL_PREFIX_STYLE,
          NEUTRAL_PREFIX_STYLE,
          ...this.contexts.map(() => NEUTRAL_PREFIX_STYLE),
          DEFAULT_MESSAGE_STYLE,
        ],
      };
    }

    const activeStyle = KNOWN_LOG_CONTEXTS[activeKnownContext].style;

    return {
      text,
      styles: Array.from({ length: this.contexts.length + 3 }, () => activeStyle),
    };
  }

  /**
   * Timer names must remain stable between time() and timeEnd(), including across
   * logger instances with the same context. Console timers supply their own duration.
   */
  private buildPlainPrefix(): string {
    return `${BASE_PREFIX}${this.contexts.map((context) => `[${context}]`).join("")}`;
  }

  /**
   * Log a standard message.
   */
  get log() {
    return this.createStyledConsoleMethod(console.log);
  }

  /**
   * Log a debug message.
   */
  get debug() {
    return this.createStyledConsoleMethod(console.debug);
  }

  /**
   * Log an info message.
   */
  get info() {
    return this.createStyledConsoleMethod(console.info);
  }

  /**
   * Log a warning message.
   */
  get warn() {
    return this.createStyledConsoleMethod(console.warn);
  }

  /**
   * Log an error message.
   */
  get error() {
    return this.createStyledConsoleMethod(console.error);
  }

  /**
   * Log a table (cannot use getter pattern due to signature).
   * The table heading line uses the same prefix styling as normal log calls.
   */
  // oxlint-disable-next-line typescript/no-explicit-any -- console.table itself types it as `any`.
  table(data: any, columns?: string[]) {
    const { text, styles } = this.buildConsoleFormat();
    console.log(text, ...styles, "Table:");
    console.table(data, columns);
  }

  /**
   * Start a timer scoped to this context.
   */
  time(label?: string) {
    console.time(`${this.buildPlainPrefix()} ${label || "Timer"}`);
  }

  /**
   * End a timer.
   */
  timeEnd(label?: string) {
    console.timeEnd(`${this.buildPlainPrefix()} ${label || "Timer"}`);
  }

  /**
   * Start a console group.
   */
  get group() {
    return this.createStyledConsoleMethod(console.group);
  }

  /**
   * Start a collapsed console group.
   */
  get groupCollapsed() {
    return this.createStyledConsoleMethod(console.groupCollapsed);
  }

  /**
   * End a console group.
   */
  groupEnd() {
    console.groupEnd();
  }

  /**
   * Log a stack trace.
   */
  get trace() {
    return this.createStyledConsoleMethod(console.trace);
  }

  private createStyledConsoleMethod(
    method: (...data: unknown[]) => void,
  ): (...data: unknown[]) => void {
    return (...args: unknown[]) => {
      const { text, styles } = this.buildConsoleFormat();
      const [firstArg, ...restArgs] = args;

      if (typeof firstArg === "string") {
        method(`${text} ${escapeConsoleFormatString(firstArg)}`, ...styles, ...restArgs);
        return;
      }

      method(text, ...styles, ...args);
    };
  }
}

/**
 * Global logger instance.
 * Use directly for simple logging, or create a contexted logger with
 * `.withContext()` for module- or flow-specific logging.
 *
 * @example
 * ```typescript
 * // Simple usage
 * logger.log('Hello world');  // [22:30:15.3] Hello world
 *
 * // With context (recommended for modules)
 * const log = logger.withContext('MyModule');
 * log.info('Started');  // [22:30:15.3][MyModule] Started
 *
 * // With known styled contexts
 * const requestLog = logger.withContext('Session').withContext('API');
 * requestLog.info('>> POST /api/session');
 * ```
 */
export const logger = new Logger();
