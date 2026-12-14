import { canAccess, homePath, NAV_BY_ROLE } from './nav';

describe('role-based navigation', () => {
  it('gives each role its own first page', () => {
    expect(homePath('STAFF')).toBe('/trips/new');
    expect(homePath('MAINTENANCE_OFFICER')).toBe('/maintenance/alerts');
    expect(homePath('FLEET_MANAGER')).toBe('/dashboard');
  });

  it('allows nested pages of a menu item', () => {
    expect(canAccess('STAFF', '/reservations/abc/pickup')).toBe(true);
  });

  it('keeps a role out of another role pages', () => {
    expect(canAccess('STAFF', '/maintenance/alerts')).toBe(false);
    expect(canAccess('MAINTENANCE_OFFICER', '/dashboard')).toBe(false);
    expect(canAccess('FLEET_MANAGER', '/trips/new')).toBe(false);
  });

  it('does not show report sub-items to staff', () => {
    expect(NAV_BY_ROLE.STAFF.some((item) => item.to.startsWith('/reports'))).toBe(false);
  });

  it('gives every top-level item an icon and none to sub items', () => {
    for (const items of Object.values(NAV_BY_ROLE)) {
      for (const item of items) {
        expect(Boolean(item.icon)).toBe(!item.sub);
      }
    }
  });
});
