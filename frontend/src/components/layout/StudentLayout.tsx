import React from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  ClipboardCheck,
  LayoutDashboard,
  ShieldCheck,
  Siren,
} from 'lucide-react';
import { PortalNavItem, PortalShell } from '@/components/layout/PortalShell';

const STUDENT_NAV_ITEMS: PortalNavItem[] = [
  { to: '/student/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/student/enrollment', label: 'Face Enrollment', icon: ShieldCheck },
  { to: '/student/attendance', label: 'Attendance', icon: ClipboardCheck },
  { to: '/student/activity', label: 'Student Activity', icon: Activity },
  { to: '/student/activity-comparison', label: 'Activity Comparison', icon: BarChart3 },
  { to: '/student/notifications', label: 'Notifications', icon: Bell },
  { to: '/student/sos', label: 'SOS', icon: Siren },
];

export const StudentLayout: React.FC = () => {
  return (
    <PortalShell
      portal="student"
      theme="student"
      portalLabel="Student Portal"
      homePath="/student/dashboard"
      navItems={STUDENT_NAV_ITEMS}
      maxWidthClass="max-w-6xl"
    />
  );
};
