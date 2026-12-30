// src/core/constants/routes.constant.js
import { USER_ROLES } from './app.constants';

class RoutePath {
  // ==================== BASE ROUTES ====================
  static ADMIN_BASE = "/admin";
  static FARMER_BASE = "/farmer";
  static DOCTOR_BASE = "/doctor";

  // ==================== PUBLIC ROUTES ====================
  static HOME = "/";
  static ABOUT = "/about";
  static FEATURES = "/features";
  static CONTACT = "/contact";
  static LOGIN = "/login";
  static ADMIN_LOGIN = "/admin/login";
  static SIGNUP = "/signup";
  static TERMS = "/terms";
  static PRIVACY = "/privacy";
  static FORGOT_PASSWORD = "/forgot-password";

  // ======================================================
  // SUPER ADMIN
  // ======================================================

  static ADMIN_DASHBOARD = `${this.ADMIN_BASE}/dashboard`;
  static ADMIN_FARMERS = `${this.ADMIN_BASE}/farmers`;
  static ADMIN_DOCTORS = `${this.ADMIN_BASE}/doctors`;
  static ADMIN_FARMS = `${this.ADMIN_BASE}/farms`;
  static ADMIN_MILK_CENTERS = `${this.ADMIN_BASE}/milk-centers`;
  static ADMIN_FEED_TYPES = `${this.ADMIN_BASE}/feed-types`;
  static ADMIN_ANIMALS = `${this.ADMIN_BASE}/animals`;
  static ADMIN_FEED_MANAGEMENT = `${this.ADMIN_BASE}/feed-management`;
  static ADMIN_MARKETPLACE = "/admin/marketplace";
  static ADMIN_REPORTS = `${this.ADMIN_BASE}/reports`;
  static ADMIN_SETTINGS = `${this.ADMIN_BASE}/settings`;
  static ADMIN_NOTIFICATIONS = `${this.ADMIN_BASE}/notifications`;

  // ======================================================
  // FARMER
  // ======================================================

  static FARMER_DASHBOARD = `${this.FARMER_BASE}/dashboard`;
  static FARMER_FARM = `${this.FARMER_BASE}/farm`;
  static FARMER_ANIMALS = `${this.FARMER_BASE}/animals`;
  static FARMER_MILK_PRODUCTION = `${this.FARMER_BASE}/milk-production`;
  static FARMER_FEED_MANAGEMENT = `${this.FARMER_BASE}/feed-management`;
  static FARMER_DMI_CALCULATOR = `${this.FARMER_BASE}/dmi-calculator`;
  static FARMER_HEALTH_RECORDS = `${this.FARMER_BASE}/health-records`;
  static FARMER_BREEDING_RECORDS = `${this.FARMER_BASE}/breeding-records`;
  static FARMER_MASTITIS_RECORDS = `${this.FARMER_BASE}/mastitis-records`;
  static FARMER_DOCTORS = `${this.FARMER_BASE}/doctors`;
  static FARMER_FINANCE_MANAGEMENT = `${this.FARMER_BASE}/finance-management`;
  static FARMER_REPORTS = `${this.FARMER_BASE}/reports`;
  static FARMER_MARKETPLACE = `${this.FARMER_BASE}/marketplace`;
  static FARMER_SETTINGS = `${this.FARMER_BASE}/settings`;
  static FARMER_NOTIFICATIONS = `${this.FARMER_BASE}/notifications`;

  // ======================================================
  // DOCTOR
  // ======================================================

  static DOCTOR_DASHBOARD = `${this.DOCTOR_BASE}/dashboard`;
  static DOCTOR_REQUESTS = `${this.DOCTOR_BASE}/requests`;
  static DOCTOR_HEALTH_REQUESTS = `${this.DOCTOR_BASE}/health-requests`;
  static DOCTOR_ASSIGNED_ANIMALS = `${this.DOCTOR_BASE}/assigned-animals`;
  static DOCTOR_HEALTH_RECORDS = `${this.DOCTOR_BASE}/health-records`;
  static DOCTOR_MASTITIS_CASES = `${this.DOCTOR_BASE}/mastitis-cases`;
  static DOCTOR_PROFILE = `${this.DOCTOR_BASE}/profile`;
  static DOCTOR_SETTINGS = `${this.DOCTOR_BASE}/settings`;
  static DOCTOR_NOTIFICATIONS = `${this.DOCTOR_BASE}/notifications`;

  // ======================================================
  // COMMON
  // ======================================================

  static PROFILE = "/profile";

  static UNAUTHORIZED = "/unauthorized";

  static NOT_FOUND = "*";
}

export const ROLE_HOME_ROUTE = {
  [USER_ROLES.ADMIN]: RoutePath.ADMIN_DASHBOARD,
  [USER_ROLES.FARMER]: RoutePath.FARMER_DASHBOARD,
  [USER_ROLES.DOCTOR]: RoutePath.DOCTOR_DASHBOARD,
};

export const ROLE_SETTINGS_ROUTE = {
  [USER_ROLES.ADMIN]: RoutePath.ADMIN_SETTINGS,
  [USER_ROLES.FARMER]: RoutePath.FARMER_SETTINGS,
  [USER_ROLES.DOCTOR]: RoutePath.DOCTOR_SETTINGS,
};

export default RoutePath;
