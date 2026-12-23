// A pretend backend for tests. It replaces the part of Axios that sends requests.
import axios, { AxiosError, AxiosHeaders, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { http } from "../api/client";

export interface Reply {
  status?: number;
  data?: unknown;
  headers?: Record<string, string>;
}
type Handler = (request: InternalAxiosRequestConfig) => Reply | Promise<Reply>;

/**
 * `routes` maps "GET /resumes/" to a function that answers it.
 * Returns the list of requests made so far, for example ["GET /resumes/"].
 */
export function mockApi(routes: Record<string, Handler>): string[] {
  const calls: string[] = [];
  const adapter = async (request: InternalAxiosRequestConfig): Promise<AxiosResponse> => {
    const path = (request.url ?? "").replace("/api/v1", "");
    const call = `${request.method?.toUpperCase()} ${path}`;
    calls.push(call);
    const handler = routes[call];
    if (!handler) throw new AxiosError(`No test route for ${call}`, "ERR_NETWORK", request);
    const { status = 200, data = null, headers = {} } = await handler(request);
    const response = { status, data, headers: new AxiosHeaders(headers), statusText: "", config: request };
    if (status >= 400) throw new AxiosError("failed", undefined, request, null, response);
    return response;
  };
  http.defaults.adapter = adapter;
  axios.defaults.adapter = adapter;
  return calls;
}

export const page = (results: unknown[], count = results.length) => ({
  data: { count, next: null, previous: null, results },
});
