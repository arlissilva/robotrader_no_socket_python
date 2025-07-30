import axios from "axios";

const api = axios.create({
  baseURL: "http://host.docker.internal:8000",//"http://localhost:8000"
});

// Intercepta cada requisição e adiciona o token atualizado
api.interceptors.request.use(config => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;

