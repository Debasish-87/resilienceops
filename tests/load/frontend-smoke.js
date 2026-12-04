import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';

export const options = {
  vus: 1,
  iterations: 5,
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<2000'],
  },
};

export default function () {
  const response = http.get(`${BASE_URL}/`);

  check(response, {
    'frontend returns HTTP 200': (r) => r.status === 200,
    'response time below 2 seconds': (r) => r.timings.duration < 2000,
  });

  sleep(1);
}
