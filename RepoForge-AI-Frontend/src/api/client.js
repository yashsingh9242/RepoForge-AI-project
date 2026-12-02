import axios from "axios";
import { mockApi } from "../data/mockData";

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").trim();
export const isDemoMode = !API_BASE_URL;

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 180000,
  headers: { Accept: "application/json" },
});

const request = (demoMethod, method, path, body, config, mockArgs) => {
  if (isDemoMode) return mockApi[demoMethod](...(mockArgs || (body === undefined ? [] : [body])));
  return client.request({ method, url: path, data: body, ...config }).then(({ data, ...response }) =>
    config?.responseType === "blob" ? { data, headers: response.headers } : data,
  );
};

export const api = {
  getHealth: () =>
    isDemoMode
      ? Promise.resolve({ status: "demo", imageProvider: "demo", models: {} })
      : client.get("/health").then(({ data }) => data),
  getDashboard: () => request("getDashboard", "get", "/dashboard"),
  getImages: () => request("getImages", "get", "/images"),
  generateImages: (payload) => request("generateImages", "post", "/images/generate", payload),
  getTasks: (params) => request("getTasks", "get", "/tasks", undefined, { params }),
  generateTasks: (payload) => request("generateTasks", "post", "/tasks/generate", payload),
  getDatasets: () => request("getDatasets", "get", "/datasets"),
  getDataset: (id) => request("getDataset", "get", `/datasets/${encodeURIComponent(id)}`, undefined, undefined, [id]),
  createEvaluation: (payload) => request("createEvaluation", "post", "/evaluations", payload),
  getEvaluations: () => request("getEvaluations", "get", "/evaluations"),
  getEvaluation: (id) => request("getEvaluation", "get", `/evaluations/${encodeURIComponent(id)}`, undefined, undefined, [id]),
  getResults: () => request("getResults", "get", "/results"),
  getReports: () => request("getReports", "get", "/reports"),
  downloadReport: (id) =>
    request("downloadReport", "get", `/reports/${encodeURIComponent(id)}/download`, undefined, { responseType: "blob" }, [id]),

  // Kept for the existing repository-focused routes.
  getRepositories: () => request("getRepositories", "get", "/repositories"),
  getTask: (id) => request("getTask", "get", `/tasks/${encodeURIComponent(id)}`, undefined, undefined, [id]),
  getGeneration: (id) => request("getGeneration", "get", `/tasks/generations/${encodeURIComponent(id)}`, undefined, undefined, [id]),
  getValidations: (params) => request("getValidations", "get", "/validations", undefined, { params }),
};

export function getErrorMessage(error) {
  return (
    error?.response?.data?.message ||
    error?.response?.data?.detail ||
    error?.message ||
    "Something went wrong while contacting the API."
  );
}

export function getItems(result) {
  if (Array.isArray(result)) return result;
  return result?.items || result?.data || [];
}

export function getExternalHttpUrl(value) {
  if (!value) return null;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}
