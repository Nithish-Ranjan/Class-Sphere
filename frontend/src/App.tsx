import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from '@/components/common/ProtectedRoute';
import { FacultyLayout } from '@/components/layout/FacultyLayout';
import { HodLayout } from '@/components/layout/HodLayout';
import { StudentLayout } from '@/components/layout/StudentLayout';
import { AuthProvider } from '@/hooks/useAuth';
import { ClassesSectionsPage } from '@/pages/ClassesSectionsPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { FacultyPage } from '@/pages/FacultyPage';
import { LoginPage } from '@/pages/LoginPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { StudentsPage } from '@/pages/StudentsPage';
import { TimetableManagementPage } from '@/pages/TimetableManagementPage';
import { FacultyActivityComparisonPage } from '@/pages/faculty/FacultyActivityComparisonPage';
import { FacultyActivityPage } from '@/pages/faculty/FacultyActivityPage';
import { FacultyAttendancePage } from '@/pages/faculty/FacultyAttendancePage';
import { FacultyClassLogPage } from '@/pages/faculty/FacultyClassLogPage';
import { FacultyDashboardPage } from '@/pages/faculty/FacultyDashboardPage';
import { FacultyProfilePage } from '@/pages/faculty/FacultyProfilePage';
import { FacultyTimetablePage } from '@/pages/faculty/FacultyTimetablePage';
import { NotificationsPage } from '@/pages/shared/NotificationsPage';
import { SosPortalPage } from '@/pages/shared/SosPortalPage';
import { StudentActivityComparisonPage } from '@/pages/student/StudentActivityComparisonPage';
import { StudentActivityPage } from '@/pages/student/StudentActivityPage';
import { StudentAttendancePage } from '@/pages/student/StudentAttendancePage';
import { StudentDashboardPage } from '@/pages/student/StudentDashboardPage';
import { StudentEnrollmentPage } from '@/pages/student/StudentEnrollmentPage';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          {/* Class Sphere Portal Gateway & Separate Portal Login Flows */}
          <Route path="/" element={<LoginPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/hod/login" element={<LoginPage portal="hod" />} />
          <Route path="/faculty/login" element={<LoginPage portal="teacher" />} />
          <Route path="/student/login" element={<LoginPage portal="student" />} />

          {/* HOD Portal */}
          <Route element={<ProtectedRoute portal="hod" allowedRoles={['hod']} />}>
            <Route element={<HodLayout />}>
              <Route path="/hod" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/timetables" element={<TimetableManagementPage />} />
              <Route path="/faculty" element={<FacultyPage />} />
              <Route path="/students" element={<StudentsPage />} />
              <Route path="/classes" element={<ClassesSectionsPage />} />
              <Route path="/notifications" element={<NotificationsPage />} />
              <Route path="/sos" element={<SosPortalPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
          </Route>

          {/* Faculty Portal */}
          <Route element={<ProtectedRoute portal="teacher" allowedRoles={['teacher']} />}>
            <Route element={<FacultyLayout />}>
              <Route path="/faculty/dashboard" element={<FacultyDashboardPage />} />
              <Route path="/faculty/timetable" element={<FacultyTimetablePage />} />
              <Route path="/faculty/attendance" element={<FacultyAttendancePage />} />
              <Route path="/faculty/class-log" element={<FacultyClassLogPage />} />
              <Route path="/faculty/activity" element={<FacultyActivityPage />} />
              <Route
                path="/faculty/activity-comparison"
                element={<FacultyActivityComparisonPage />}
              />
              <Route path="/faculty/notifications" element={<NotificationsPage />} />
              <Route path="/faculty/sos" element={<SosPortalPage />} />
              <Route path="/faculty/profile" element={<FacultyProfilePage />} />
            </Route>
          </Route>

          {/* Student Portal */}
          <Route element={<ProtectedRoute portal="student" allowedRoles={['student']} />}>
            <Route element={<StudentLayout />}>
              <Route path="/student" element={<Navigate to="/student/dashboard" replace />} />
              <Route path="/student/dashboard" element={<StudentDashboardPage />} />
              <Route path="/student/enrollment" element={<StudentEnrollmentPage />} />
              <Route path="/student/attendance" element={<StudentAttendancePage />} />
              <Route path="/student/activity" element={<StudentActivityPage />} />
              <Route
                path="/student/activity-comparison"
                element={<StudentActivityComparisonPage />}
              />
              <Route path="/student/notifications" element={<NotificationsPage />} />
              <Route path="/student/sos" element={<SosPortalPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
};

export default App;
