import './globals.css';

export const metadata = {
  title: 'SafetyLens',
  description: 'Real-time PPE compliance monitor — powered by Roboflow Workflows',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
