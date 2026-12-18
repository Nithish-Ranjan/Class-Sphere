import React from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  BookOpenText,
  CalendarClock,
  ClipboardCheck,
  LayoutDashboard,
  Siren,
  UserCircle2,
} from 'lucide-react';
import { PortalNavItem, PortalShell } from '@/components/layout/PortalShell';

const FACULTY_NAV_ITEMS: PortalNavItem[] = [
  { to: '/faculty/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/faculty/timetable', label: 'Timetable', icon: CalendarClock },
  { to: '/faculty/attendance', label: 'Attendance', icon: ClipboardCheck },
  { to: '/faculty/class-log', label: 'Class Log', icon: BookOpenText },
  { to: '/faculty/activity', label: 'Activity', icon: Activity },
  { to: '/faculty/activity-comparison', label: 'Comparison', icon: BarChart3 },
  { to: '/faculty/notifications', label: 'Notifications', icon: Bell },
  { to: '/faculty/sos', label: 'SOS', icon: Siren },
  { to: '/faculty/profile', label: 'Profile', icon: UserCircle2 },
];

export const FacultyLayout: React.FC = () => {
  return (
    <PortalShell
      portal="teacher"
      theme="teacher"
      portalLabel="Faculty Portal"
      homePath="/faculty/dashboard"
      navItems={FACULTY_NAV_ITEMS}
    />
  );
};
