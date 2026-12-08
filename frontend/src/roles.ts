import type { Role } from './api'

export const roles: Record<Role, string> = {
  super_admin: 'Platform administrator',
  administrator: 'Centre administrator',
  teacher: 'Teacher',
  accountant: 'Accountant',
}

export const canEditCentre = (role: Role) => role === 'super_admin' || role === 'administrator'
