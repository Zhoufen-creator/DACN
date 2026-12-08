export type Role = 'ADMIN' | 'ANALYST'
export type User = { id: number; username: string; full_name: string; role: Role; is_active: boolean }
