import "./globals.css";

export const metadata = {
  title: "ParcelPilot Support Agent",
  description: "Internal support assistant for ParcelPilot operations"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (() => {
                const ignored = [
                  "MetaMask extension not found",
                  "Backpack was unable to override window.ethereum"
                ];
                const originalError = console.error.bind(console);
                console.error = (...args) => {
                  const message = args.map((arg) => String(arg)).join(" ");
                  if (ignored.some((text) => message.includes(text))) return;
                  originalError(...args);
                };
              })();
            `
          }}
        />
      </head>
      <body>
        {children}
      </body>
    </html>
  );
}
