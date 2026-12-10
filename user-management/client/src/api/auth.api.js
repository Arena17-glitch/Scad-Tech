import apiClient from "./client";

export async function loginApi(payload) {
  const { data } = await apiClient.post("/auth/login/", payload);
  return data;
}

export async function registerApi(payload) {
  const { data } = await apiClient.post("/auth/register/", payload);
  return data;
}

export async function refreshApi(refresh) {
  const { data } = await apiClient.post("/auth/refresh/", { refresh });
  return data;
}

export async function logoutApi(refresh) {
  const { data } = await apiClient.post("/auth/logout/", { refresh });
  return data;
}

export async function getMeApi() {
  const { data } = await apiClient.get("/auth/me/");
  return data;
}

export async function updateMeApi(payload) {
  const { data } = await apiClient.patch("/auth/me/", payload);
  return data;
}

export async function changePasswordApi(payload) {
  const { data } = await apiClient.post("/auth/change-password/", payload);
  return data;
}
