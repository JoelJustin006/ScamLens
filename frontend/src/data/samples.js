export const SAMPLE_SCENARIOS = [
  {
    id: 'kyc-sms',
    label: 'Bank KYC SMS',
    channel: 'sms',
    text: 'Dear customer, your HDFC Bank account KYC has expired. Click https://bit.ly/hdfc-kyc-now and share your OTP immediately to avoid account suspension.',
  },
  {
    id: 'whatsapp-job',
    label: 'WhatsApp Job Offer',
    channel: 'whatsapp',
    text: 'Hi! Our HR team found your profile on WhatsApp for a work from home part-time job. Pay a registration fee of $25 today to earn $300 daily.',
  },
  {
    id: 'courier-fee',
    label: 'Courier Customs Fee',
    channel: 'sms',
    text: 'FedEx Alert: Your package is held at customs. Pay a customs fee immediately via our payment link https://fedex-clear.example.com/pay',
  },
  {
    id: 'police-call',
    label: 'Police Impersonation',
    channel: 'voice',
    text: 'Caller: This is Cyber Crime Police Department. An arrest warrant has been issued. Keep this confidential and transfer money immediately to settle the penalty.',
  },
  {
    id: 'benign-bank',
    label: 'Benign Bank Update',
    channel: 'auto',
    text: 'I visited HDFC Bank this afternoon to update my passbook and check my account balance.',
  },
]

export const CHANNEL_OPTIONS = [
  { value: 'auto', label: 'Auto-detect' },
  { value: 'sms', label: 'SMS' },
  { value: 'whatsapp', label: 'WhatsApp' },
  { value: 'email', label: 'Email' },
  { value: 'web', label: 'Website / Ad' },
  { value: 'social', label: 'Social Media' },
  { value: 'voice', label: 'Phone-call Transcript' },
  { value: 'other', label: 'Other / Unknown' },
]
