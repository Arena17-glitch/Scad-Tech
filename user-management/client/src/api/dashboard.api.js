import apiClient from "./client";

export async function getDashboardStatsApi() {
  const { data } = await apiClient.get("/dashboard/stats/");
  return data;
}
