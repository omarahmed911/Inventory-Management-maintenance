// api/userService.js
import api from './axios';

export async function createUser(formData) {
  await api.get("/auth/csrf-cookie/");
  return api.post("/auth/create/", formData);
}

