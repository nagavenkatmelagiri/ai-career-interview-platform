import { isAxiosError } from "axios";

export type FieldErrors = Record<string, string>;

/** Every failed request becomes one of these, so pages handle a single kind of error. */
export class ApiError extends Error {
  status: number | null; // null when no answer arrived
  code: string | null;
  fieldErrors: FieldErrors;

  constructor(message: string, status: number | null = null, code: string | null = null, fieldErrors: FieldErrors = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (!isAxiosError(error)) return new ApiError("Something went wrong. Please try again.");
  if (!error.response) {
    return new ApiError("Could not reach the server. Check that it is running and try again.");
  }

  const { status, headers } = error.response;
  const body: unknown = error.response.data;
  if (status === 429) {
    return new ApiError(`Too many attempts. Please try again ${waitText(headers["retry-after"])}.`, status, "throttled");
  }
  if (isRecord(body) && typeof body.detail === "string") {
    return new ApiError(body.detail, status, typeof body.code === "string" ? body.code : null);
  }
  const fieldErrors = status === 400 ? readFieldErrors(body) : {};
  if (Object.keys(fieldErrors).length > 0) {
    return new ApiError("Please correct the highlighted fields.", status, "invalid", fieldErrors);
  }
  return new ApiError("The server could not complete the request. Please try again later.", status);
}

/** Django lists form problems by field: {"email": ["Enter a valid email address."]}. */
function readFieldErrors(body: unknown): FieldErrors {
  const errors: FieldErrors = {};
  if (!isRecord(body)) return errors;
  for (const [field, messages] of Object.entries(body)) {
    if (Array.isArray(messages)) errors[field] = messages.join(" ");
  }
  return errors;
}

function waitText(retryAfter: unknown): string {
  const seconds = Number(retryAfter);
  if (!Number.isFinite(seconds) || seconds <= 0) return "later";
  if (seconds < 90) return `in ${Math.ceil(seconds)} seconds`;
  return `in ${Math.ceil(seconds / 60)} minutes`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
