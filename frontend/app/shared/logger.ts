/* oxlint-disable no-console */

/**
 * Console logging with a timestamp and an optional context, such as `[20:31:05.3][Events]`.
 * Modules create one with `logger.withContext("Events")`. Known contexts get autocomplete
 * and color their whole line in the browser console.
 */

const KNOWN_LOG_CONTEXTS = {
  API: "color: #22d3ee",
  Events: "color: #10b981",
  Session: "color: #a68b5b",
} as const;
const NEUTRAL_PREFIX_STYLE = "color: #bfbfbf";

type KnownLogContext = keyof typeof KNOWN_LOG_CONTEXTS;
type LogContext = KnownLogContext | (string & {});
type ConsoleMethod = (...data: unknown[]) => void;

function isKnownLogContext(context: LogContext | null): context is KnownLogContext {
  return context != null && context in KNOWN_LOG_CONTEXTS;
}

/** `hh:mm:ss.t`, with tenths of a second. */
function getTimestamp(): string {
  const now = new Date();
  const time = [now.getHours(), now.getMinutes(), now.getSeconds()]
    .map((part) => String(part).padStart(2, "0"))
    .join(":");
  return `${time}.${Math.floor(now.getMilliseconds() / 100)}`;
}

class Logger {
  constructor(private readonly context: LogContext | null = null) {}

  withContext(context: LogContext): Logger {
    return new Logger(context);
  }

  get log() {
    return this.styled(console.log);
  }

  get debug() {
    return this.styled(console.debug);
  }

  get info() {
    return this.styled(console.info);
  }

  get warn() {
    return this.styled(console.warn);
  }

  get error() {
    return this.styled(console.error);
  }

  private styled(method: ConsoleMethod): ConsoleMethod {
    return (...args: unknown[]) => {
      const style = isKnownLogContext(this.context) ? KNOWN_LOG_CONTEXTS[this.context] : null;
      const prefix = `%c[${getTimestamp()}]${this.context == null ? "" : `[${this.context}]`}%c`;
      const styles = [style ?? NEUTRAL_PREFIX_STYLE, style ?? ""];
      const [first, ...rest] = args;
      // A string message joins the format string, so its own `%` must not act as directives.
      if (typeof first === "string") {
        method(`${prefix} ${first.replaceAll("%", "%%")}`, ...styles, ...rest);
      } else {
        method(prefix, ...styles, ...args);
      }
    };
  }
}

export const logger = new Logger();
