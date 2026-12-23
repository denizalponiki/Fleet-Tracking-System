/**
 * US-50 · The jury demo, end to end (docs/system_vision.md §11, demo scenario #322).
 *
 * Runs on the seeded Compose stack: driver@, passenger@, maintenance@ and manager@fleetsync.example,
 * 06 FS 101 (service close), 06 FS 102 (minibus, 59,450 km, OIL_CHANGE due at 60,000 km) and the
 * Konya campus. Every demo step is a named test.step, so a failure report says which step broke (AC2).
 * Steps map to TC-E2E-01 … TC-E2E-05 in docs/test_plans_and_coverage.md §6.14.
 *
 * The data is used up by one run (the reservation, the service record): run it on a freshly seeded
 * stack, e.g. `docker compose down -v` before starting it again (see e2e/README.md).
 */
import { type Browser, type Locator, type Page, expect, test } from '@playwright/test';

const PASSWORD = process.env.E2E_PASSWORD ?? '';
const DESTINATION = 'Konya';
const RECOMMENDED = '06 FS 102';
const BLOCKED = '06 FS 101';
const PICKUP_KM = '59450';
const RETURN_KM = '60020'; // passes the 60,000 km oil change: the return must raise the alert

type Role = 'driver' | 'passenger' | 'maintenance' | 'manager';

/**
 * The pickup checklist opens 2 hours before the start (#375), and a start cannot be in the past.
 * The next full hour plus one hour is always 1 to 2 hours ahead.
 */
function tripWindow(now = new Date()) {
  const start = new Date(now);
  start.setUTCMinutes(0, 0, 0);
  start.setUTCHours(start.getUTCHours() + 2);
  const end = new Date(start.getTime() + 10 * 60 * 60 * 1000);
  return { start: localInput(start), end: localInput(end) };
}

/** Value for an <input type="datetime-local">; the browser runs in UTC (playwright.config.ts). */
function localInput(moment: Date) {
  return moment.toISOString().slice(0, 16);
}

async function signIn(browser: Browser, role: Role): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto('/login');
  await page.locator('input[type=email]').fill(`${role}@fleetsync.example`);
  await page.locator('input[type=password]').fill(PASSWORD);
  await page.keyboard.press('Enter');
  await expect(page.locator('nav')).toBeVisible();
  return page;
}

/** Opens a page from the side menu. Menu groups can be collapsed, so follow the link's address. */
async function openFromMenu(page: Page, text: string) {
  const href = await page.locator('nav a', { hasText: text }).first().getAttribute('href');
  expect(href, `menu link "${text}"`).toBeTruthy();
  await page.evaluate((url) => {
    history.pushState({}, '', url);
    dispatchEvent(new PopStateEvent('popstate'));
  }, href as string);
  await page.waitForLoadState('networkidle');
}

async function choose(select: Locator, optionText: string) {
  const value = await select.locator('option', { hasText: optionText }).first().getAttribute('value');
  expect(value, `option "${optionText}"`).toBeTruthy();
  await select.selectOption(value as string);
}

async function tickAll(page: Page) {
  for (const box of await page.locator('main input[type=checkbox]').all()) {
    if (!(await box.isChecked())) await box.check();
  }
}

test('jury demo: steps 1-7 of system_vision.md §11', async ({ browser }) => {
  expect(PASSWORD, 'set E2E_PASSWORD to the DEMO_SEED_PASSWORD used by the seed').not.toBe('');
  const { start, end } = tripWindow();
  const driver = await signIn(browser, 'driver');

  await test.step('Step 1 · A staff member requests a vehicle for a trip (TC-E2E-01)', async () => {
    await openFromMenu(driver, 'New trip request');
    await choose(driver.getByLabel('Destination', { exact: true }), DESTINATION);
    await driver.getByLabel('Start', { exact: true }).fill(start);
    await driver.getByLabel('End', { exact: true }).fill(end);
    await driver.getByLabel('Seats needed', { exact: true }).fill('7');
    await driver.getByLabel('Estimated distance (km)', { exact: true }).fill('400');
    await driver.getByLabel('Purpose', { exact: true }).fill('Demo trip to Konya campus');
    const sharing = driver.locator('main input[type=checkbox]').first();
    if (!(await sharing.isChecked())) await sharing.check();
    await driver.getByRole('button', { name: 'Find suitable vehicles' }).click();
    await expect(driver.getByTestId('recommended').first()).toBeVisible();
  });

  await test.step('Step 2 · The vehicle whose service is close is blocked with a reason; a suitable one is recommended (TC-E2E-01)', async () => {
    const blocked = driver.getByTestId('blocked').filter({ hasText: BLOCKED });
    await expect(blocked).toBeVisible();
    await expect(blocked).toContainText(/maintenance|service/i);
    await expect(driver.getByTestId('recommended').filter({ hasText: RECOMMENDED })).toBeVisible();
    await driver.getByRole('button', { name: `Reserve ${RECOMMENDED}` }).click();
    await expect(driver.getByRole('heading', { name: 'Reservation confirmed' })).toBeVisible();
  });

  await test.step('Step 3 · A colleague travelling to the same destination joins the ride (TC-E2E-02)', async () => {
    const passenger = await signIn(browser, 'passenger');
    await openFromMenu(passenger, 'Ride matches');
    await choose(passenger.getByLabel('Destination', { exact: true }), DESTINATION);
    await passenger.getByLabel('Departure', { exact: true }).fill(start);
    await passenger.getByLabel('Seats', { exact: true }).fill('1');
    await passenger.getByRole('button', { name: /Search|Find/ }).first().click();
    const ride = passenger.locator('li', { hasText: RECOMMENDED }).first();
    await ride.getByRole('button', { name: /^Join this ride/ }).click();
    await expect(ride.getByText('Joined', { exact: true })).toBeVisible();
    await passenger.context().close();
  });

  await test.step('Step 4 · The driver picks up the vehicle with the checklist (TC-E2E-03)', async () => {
    await openFromMenu(driver, 'Pickup checklist');
    await driver.getByRole('button', { name: new RegExp(RECOMMENDED) }).first().click();
    await driver.getByLabel('Odometer (km)', { exact: true }).fill(PICKUP_KM);
    await driver.getByLabel('Fuel level (%)', { exact: true }).fill('90');
    await tickAll(driver);
    await driver.getByRole('button', { name: /Complete|Confirm|Save|Submit|Record/ }).last().click();
    await expect(driver.getByRole('heading', { name: 'Pickup recorded' })).toBeVisible();
  });

  await test.step('Step 5 · On return the service falls due, the vehicle goes to maintenance and the officer is notified (TC-E2E-03, TC-E2E-04)', async () => {
    await openFromMenu(driver, 'Return checklist');
    await driver.getByRole('button', { name: new RegExp(RECOMMENDED) }).first().click();
    await driver.getByLabel('Odometer (km)', { exact: true }).fill(RETURN_KM);
    await driver.getByLabel('Fuel level (%)', { exact: true }).fill('40');
    await tickAll(driver);
    await driver.getByRole('button', { name: /Complete|Confirm|Save|Submit|Record/ }).last().click();
    await expect(driver.getByRole('heading', { name: 'Return completed' })).toBeVisible();
    await expect(driver.getByRole('heading', { name: 'Maintenance alert raised on return' })).toBeVisible();
    await expect(driver.getByTestId('alert').filter({ hasText: RECOMMENDED })).toBeVisible();
    await expect(driver.locator('main')).toContainText(/in maintenance/i);

    const officer = await signIn(browser, 'maintenance');
    await openFromMenu(officer, 'Alerts');
    await expect(officer.getByTestId('alert-row').filter({ hasText: RECOMMENDED })).toBeVisible();
    await officer.context().close();
  });

  await test.step('Step 6 · The maintenance officer records the service and the vehicle is available again (TC-E2E-04)', async () => {
    const officer = await signIn(browser, 'maintenance');
    await openFromMenu(officer, 'Record service');
    await choose(officer.getByLabel('Vehicle', { exact: true }), RECOMMENDED);
    await expect(officer.locator('main input[type=checkbox]').first()).toBeVisible();
    await tickAll(officer);
    await officer.getByLabel('Odometer (km)', { exact: true }).fill(RETURN_KM);
    await officer.getByLabel('Cost (TRY, optional)', { exact: true }).fill('1850');
    await officer.getByLabel('Workshop (optional)', { exact: true }).fill('Campus garage');
    await officer.getByRole('button', { name: 'Save service record' }).click();
    await expect(officer.getByRole('heading', { name: 'Service recorded' })).toBeVisible();
    await expect(officer.locator('main')).toContainText(new RegExp(`${RECOMMENDED} is available again`, 'i'));
    await expect(officer.locator('main')).toContainText(/1 alert was resolved/i);
    await officer.context().close();
  });

  await test.step('Step 7 · The fleet manager sees cost, carbon and utilisation for the period (TC-E2E-05)', async () => {
    const manager = await signIn(browser, 'manager');
    await openFromMenu(manager, 'Dashboard');
    await expect(manager.getByRole('heading', { name: 'Fleet overview' })).toBeVisible();
    for (const tile of ['Total cost', 'Carbon footprint', 'Utilisation']) {
      await expect(manager.locator('main').getByText(tile, { exact: true }).first()).toBeVisible();
    }
    await expect(manager.getByRole('heading', { name: 'Utilisation by vehicle' })).toBeVisible();
    await expect(manager.locator('main [role=alert]')).toHaveCount(0);
    await manager.context().close();
  });
});
