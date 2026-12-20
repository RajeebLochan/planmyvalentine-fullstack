import { expect, test } from "@playwright/test";

test("register → plan → invite → RSVP → memory", async ({ page }) => {
  await page.goto("/app");
  await page.getByRole("button", { name: /Aarav/i }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  // Logout is async; wait for its redirect before visiting /register,
  // otherwise the still-signed-in session bounces back to /app.
  await expect(page).not.toHaveURL(/\/app/);
  await page.goto("/register");
  await page.getByLabel("What should we call you?").fill("Riya");
  await page.getByLabel("Email").fill("riya@example.com");
  await page.getByLabel("Password").fill("a-secure-demo-password");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /create my space/i }).click();
  await expect(page).toHaveURL(/onboarding/);
  for (let step = 0; step < 4; step += 1)
    await page.getByRole("button", { name: /continue/i }).click();
  await page.getByRole("button", { name: /plan our first date/i }).click();
  await expect(page).toHaveURL(/plans\/new/);
  for (let step = 0; step < 5; step += 1)
    await page.getByRole("button", { name: /continue/i }).click();
  await page
    .getByRole("checkbox", { name: /planning inputs are sent securely/i })
    .check();
  await page.getByRole("button", { name: /create with AI/i }).click();
  await expect(
    page.getByRole("heading", { name: /casual date in bhubaneswar/i }),
  ).toBeVisible();
  const planUrl = page.url();
  await page.getByRole("link", { name: /create invitation/i }).click();
  await page.getByLabel("Recipient name").fill("Arjun");
  await page.getByRole("button", { name: /create secure invitation/i }).click();
  await expect(
    page.getByRole("heading", { name: /ready to make their day/i }),
  ).toBeVisible();
  await page.getByRole("link", { name: /open invitation/i }).click();
  await page.getByRole("button", { name: /i’m in/i }).click();
  await expect(page.getByText(/RSVP saved/i)).toBeVisible();
  await page.goto(planUrl);
  await page.getByRole("button", { name: /mark completed/i }).click();
  await page.getByRole("link", { name: /turn into a memory/i }).click();
  await page.getByLabel("Memory title").fill("Our golden hour");
  await page
    .getByLabel("The story")
    .fill("We forgot the clock and remembered the feeling.");
  await page.getByLabel("Favourite moment").fill("The postcard exchange.");
  await page.getByRole("button", { name: /save memory/i }).click();
  await expect(page.getByText("Our golden hour")).toBeVisible();
});
