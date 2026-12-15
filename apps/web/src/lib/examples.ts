// Fictional samples for "Try an example". Companies and people here are made up.
export type Example = { id: string; label: string; text: string };

export const EXAMPLES: Example[] = [
  {
    id: "fee-scam",
    label: "Scam asking for a fee",
    text:
      "Congratulations! You are selected for Data Entry at MegaMart India without interview. " +
      "Pay Rs 2,999 registration fee for your laptop. Reply within 2 hours. Contact " +
      "megamart.hr.jobs@gmail.com, WhatsApp only. Earn Rs 45,000/week for 2 hours a day.",
  },
  {
    id: "hinglish-scam",
    label: "Hinglish scam asking for an OTP",
    text:
      "Aapka selection ho gaya hai MegaMart work from home job me. Joining ke liye Rs 1,499 " +
      "registration fees bharna hoga. Aaj raat 10 baje tak payment karo warna seat cancel. " +
      "Apna OTP bhejo verification ke liye. Contact sirf Telegram pe.",
  },
  {
    id: "startup-gmail",
    label: "Small startup using Gmail",
    text:
      "Hi Rahul, thanks for the call yesterday! Chaiwala Labs is a 5-person startup and we'd love " +
      "to have you as a marketing intern. Stipend is Rs 8,000/month. Email me at " +
      "chaiwalalabs@gmail.com and send your college ID on WhatsApp.",
  },
];
