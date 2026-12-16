import apiClient from "./client";

export async function getFrappeIssuesApi(status = "Open") {
  const { data } = await apiClient.get("/frappe/issues/", {
    params: { status },
  });
  return data.issues || [];
}

export async function createFrappeIssueApi(payload) {
  const { data } = await apiClient.post("/frappe/issues/create/", payload);
  return data.issue;
}

export async function getFrappeTodosApi(status = "Open") {
  const { data } = await apiClient.get("/frappe/todos/", {
    params: { status },
  });
  return data.todos || [];
}

export async function createFrappeTodoApi(payload) {
  const { data } = await apiClient.post("/frappe/todos/create/", payload);
  return data.todo;
}

export async function sendFrappeEmailApi(payload) {
  const { data } = await apiClient.post("/frappe/send-email/", payload);
  return data;
}

export async function uploadFrappeFileApi(file, onProgress) {
  const formData = new FormData();
  formData.append("file", file);

  const { data } = await apiClient.post("/frappe/upload-file/", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (progressEvent) => {
      if (onProgress && progressEvent.total) {
        const percentCompleted = Math.round(
          (progressEvent.loaded * 100) / progressEvent.total
        );
        onProgress(percentCompleted);
      }
    },
  });
  return data;
}

export async function pullFrappeProfileApi() {
  const { data } = await apiClient.get("/frappe/profile/");
  return data;
}

export async function syncFrappeProfileApi(payload) {
  const { data } = await apiClient.patch("/frappe/profile/", payload);
  return data;
}
