import type { Config } from "@react-router/dev/config";

export default {
  // A static single-page app: FastAPI owns the server, so nothing renders on Node.
  ssr: false,
} satisfies Config;
