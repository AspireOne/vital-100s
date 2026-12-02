import { type RouteConfig, index, layout, route } from "@react-router/dev/routes";

export default [
  layout("pages/layout.tsx", [
    index("pages/purifier.tsx"),
    route("history", "pages/history.tsx"),
    route("device", "pages/device.tsx"),
  ]),
] satisfies RouteConfig;
