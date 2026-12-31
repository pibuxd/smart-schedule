import type { MyLeaveOut } from '../../api/generated/model'

export const LEAVE_STATUS: Record<MyLeaveOut['status'], string> = {
  pending: 'Czeka na kierownika',
  approved: 'Zatwierdzony',
  rejected: 'Niezatwierdzony',
  cancelled: 'Wycofany',
}

export const isActiveLeave = (leave: MyLeaveOut) => leave.status === 'pending' || leave.status === 'approved'
