import React from 'react';
import {
  Bell,
  BookOpen,
  CalendarClock,
  GraduationCap,
  LayoutDashboard,
  Settings,
  Siren,
  Users,
} from 'lucide-react';
import { PortalNavItem, PortalShell } from '@/components/layout/PortalShell';

const HOD_NAV_ITEMS: PortalNavItem[] = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/timetables', label: 'Timetables', icon: CalendarClock },
  { to: '/faculty', label: 'Faculty', icon: Users },
  { to: '/students', label: 'Students', icon: GraduationCap },
  { to: '/classes', label: 'Classes & Sections', icon: BookOpen },
  { to: '/notifications', label: 'Notifications', icon: Bell },
  { to: '/sos', label: 'SOS', icon: Siren },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const HodLayout: React.FC = () => {
  return (
    <PortalShell
      portal="hod"
      theme="hod"
      portalLabel="HOD Portal"
      homePath="/dashboard"
      navItems={HOD_NAV_ITEMS}
    />
  );
};
