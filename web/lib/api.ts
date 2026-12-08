import type {
  Assignment,
  AssignmentCreate,
  AssignmentPatch,
  Batch,
  BatchDetail,
  BatchStats,
  Cluster,
  Course,
  CourseDetail,
  EvalRun,
  PairPage,
  PairDetail,
  PairQuery,
  PairSummary,
  ReviewStatus,
  StudentView,
  User,
} from "./types";

/** A non-2xx answer from the API, with FastAPI's `detail` flattened to one sentence. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const BASE = "/api"; // proxied to FastAPI by next.config.ts; cookies stay same-origin

function describe(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{loc: ["body", "email"], msg: "..."}]
    const parts = detail.map((d: { loc?: unknown[]; msg?: string }) => {
      const field = (d.loc ?? []).filter((p) => p !== "body").join(".");
      return field ? `${field}: ${d.msg}` : String(d.msg);
    });
    if (parts.length) return parts.join("; ");
  }
  return fallback;
}

async function failure(res: Response): Promise<ApiError> {
  let detail: unknown;
  try {
    detail = ((await res.json()) as { detail?: unknown }).detail;
  } catch {
    // body was not JSON (proxy error page, etc.)
  }
  return new ApiError(res.status, describe(detail, `Request failed (${res.status})`));
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      credentials: "same-origin",
      cache: "no-store",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (!res.ok) throw await failure(res);
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

function query(params: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  pairs: {
    get: (id: number) => request<PairDetail>("GET", `/pairs/${id}`),
    review: (id: number, body: { status: ReviewStatus; note: string | null }) =>
      request<PairSummary>("PATCH", `/pairs/${id}/review`, body),
  },
  eval: {
    latest: () => request<EvalRun>("GET", "/eval/latest"),
  },
  auth: {
    register: (body: { name: string; email: string; password: string }) =>
      request<User>("POST", "/auth/register", body),
    login: (body: { email: string; password: string }) =>
      request<User>("POST", "/auth/login", body),
    logout: () => request<void>("POST", "/auth/logout"),
    me: () => request<User>("GET", "/auth/me"),
  },
  courses: {
    list: () => request<Course[]>("GET", "/courses"),
    create: (body: { name: string; code: string; term: string }) =>
      request<Course>("POST", "/courses", body),
    get: (id: number) => request<CourseDetail>("GET", `/courses/${id}`),
    createAssignment: (courseId: number, body: AssignmentCreate) =>
      request<Assignment>("POST", `/courses/${courseId}/assignments`, body),
  },
  assignments: {
    get: (id: number) => request<Assignment>("GET", `/assignments/${id}`),
    patch: (id: number, body: AssignmentPatch) =>
      request<Assignment>("PATCH", `/assignments/${id}`, body),
    batches: (id: number) => request<Batch[]>("GET", `/assignments/${id}/batches`),
  },
  batches: {
    get: (id: number) => request<BatchDetail>("GET", `/batches/${id}`),
    remove: (id: number) => request<void>("DELETE", `/batches/${id}`),
    eventsUrl: (id: number) => `${BASE}/batches/${id}/events`,
    exportUrl: (id: number) => `${BASE}/batches/${id}/export.csv`,
    pairs: (id: number, params: PairQuery) =>
      request<PairPage>("GET", `/batches/${id}/pairs${query(params)}`),
    clusters: (id: number) => request<Cluster[]>("GET", `/batches/${id}/clusters`),
    stats: (id: number) => request<BatchStats>("GET", `/batches/${id}/stats`),
    student: (id: number, key: string) =>
      request<StudentView>("GET", `/batches/${id}/students/${encodeURIComponent(key)}`),
  },
};

/**
 * Multipart zip upload. fetch() cannot report upload progress, so this uses XHR.
 * `onProgress` receives 0..1 of the request body sent.
 */
export function uploadBatch(
  assignmentId: number,
  file: File,
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<Batch> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/assignments/${assignmentId}/batches`);
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(e.loaded / e.total);
    };
    xhr.onerror = () => reject(new ApiError(0, "Upload failed. Check your connection."));
    xhr.onabort = () => reject(new ApiError(0, "Upload cancelled."));
    xhr.onload = () => {
      let payload: unknown;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        // not JSON
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload as Batch);
      } else {
        const detail = (payload as { detail?: unknown } | undefined)?.detail;
        reject(new ApiError(xhr.status, describe(detail, `Upload failed (${xhr.status})`)));
      }
    };
    signal?.addEventListener("abort", () => xhr.abort());
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
