/*
 * Jesus Worldwide site settings: the ONE place to set the giving links.
 *
 * ┌──────────────────────────────────────────────────────────────────────┐
 * │ OWNER TO PROVIDE: the donation link.                                 │
 * │ Until donateUrl is filled in, every "Give" button on the site shows  │
 * │ "Online giving opens soon" and points people to the contact email.   │
 * │ Paste the link exactly as the provider gives it, then redeploy.      │
 * └──────────────────────────────────────────────────────────────────────┘
 *
 * Examples of what goes here (create these yourself; never share a password):
 *   Paystack payment page   https://paystack.com/pay/your-page-name   (Ghana: mobile money + cards)
 *   PayPal donate button    https://www.paypal.com/donate/?hosted_button_id=XXXXXXXX
 */
window.JW_CONFIG = {
  // Main giving link (shown as the big "Give now" button). "" = not set yet.
  donateUrl: "", // ← OWNER: paste the main donation link here
  donateLabel: "Give now",
  donateNote: "", // e.g. "Mobile money (MTN, Telecel, AirtelTigo) and cards, via Paystack"

  // Optional second link, e.g. PayPal for givers outside Ghana. "" = hidden.
  donateAltUrl: "",
  donateAltLabel: "Give with PayPal",

  contactEmail: "jesusworldwide.hvn@gmail.com",
  siteUrl: "https://jesusisworldwide.vercel.app",
  youtube: "https://www.youtube.com/@JesusIsWorldwide"
};
