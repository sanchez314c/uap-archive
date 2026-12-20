const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

export async function fetcher<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new ApiError(`API error: ${res.statusText}`, res.status);
  }
  return res.json();
}

export function apiUrl(
  path: string,
  params?: Record<string, string | number | boolean | null | undefined>,
): string {
  const url = new URL(path, API_URL.endsWith("/") ? API_URL : API_URL + "/");
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== "") {
        url.searchParams.set(k, String(v));
      }
    });
  }
  return url.toString();
}

// Asset endpoints
export const getAssets = (
  page = 1,
  pageSize = 20,
  filters?: Record<string, string>,
) => apiUrl("browse", { page, per_page: pageSize, ...filters });

// Source endpoints
export const getSources = () => apiUrl("sources");

// Video endpoints
export const getVideo = (id: string) => apiUrl(`videos/${id}`);

// Stats
export const getStats = () => apiUrl("stats");
