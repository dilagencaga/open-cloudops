import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const API_TOKEN = __ENV.CLOUDOPS_API_TOKEN || "local-dev-token-cloudops";

export const options = {
  scenarios: {
    vu_1: {
      executor: "constant-vus",
      vus: 1,
      duration: "10s",
      startTime: "0s",
      tags: { vu_tier: "1_vu" },
    },
    vu_5: {
      executor: "constant-vus",
      vus: 5,
      duration: "10s",
      startTime: "12s",
      tags: { vu_tier: "5_vu" },
    },
    vu_10: {
      executor: "constant-vus",
      vus: 10,
      duration: "10s",
      startTime: "24s",
      tags: { vu_tier: "10_vu" },
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"],
  },
};

export default function () {
  const res = http.get(`${BASE_URL}/api/v1/deployments`, {
    headers: {
      Authorization: `Bearer ${API_TOKEN}`,
    },
  });

  check(res, {
    "status is 200": (r) => r.status === 200,
    "returns deployments array": (r) => {
      try {
        const body = r.json();
        return Array.isArray(body.items);
      } catch {
        return false;
      }
    },
  });

  sleep(0.2);
}
