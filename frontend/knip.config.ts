import type { KnipConfig } from "knip";

const config: KnipConfig = {
  ignoreIssues: {
    // Generated from the backend's OpenAPI document; every schema type is part of the contract.
    "generated/api/schema.ts": ["types"],
  },
};

export default config;
