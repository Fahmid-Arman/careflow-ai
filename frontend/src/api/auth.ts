import { apiClient } from './client'
import type { CurrentUser } from './types'

export async function getCsrf(): Promise<void> {
  await apiClient.get('/auth/csrf/')
}

export async function login(
  username: string,
  password: string,
): Promise<CurrentUser> {
  const response = await apiClient.post<CurrentUser>('/auth/login/', {
    username,
    password,
  })
  return response.data
}

export async function logout(): Promise<void> {
  await apiClient.post('/auth/logout/')
}

export async function getMe(): Promise<CurrentUser> {
  const response = await apiClient.get<CurrentUser>('/auth/me/')
  return response.data
}
