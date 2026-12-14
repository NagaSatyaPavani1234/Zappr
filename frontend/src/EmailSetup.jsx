const LINK = 'font-medium text-maroon underline decoration-gold underline-offset-4'

/** How the owner connects their own Gmail. The password is typed into the .env file, never into this page. */
export default function EmailSetup() {
  return (
    <div className="space-y-3">
      <p>Email is not set up yet. It is free and you do it once. Your customers do not set up anything.</p>
      <ol className="list-decimal space-y-2 pl-5">
        <li>
          Turn on <a className={LINK} href="https://myaccount.google.com/security" target="_blank" rel="noreferrer">2-Step Verification</a> in the shop's Google account.
        </li>
        <li>
          Make an <a className={LINK} href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">app password</a> called Zappr. Google shows 16 letters.
        </li>
        <li>Open the file backend\.env in Notepad. Put your Gmail after GMAIL_ADDRESS= and the 16 letters after GMAIL_APP_PASSWORD=, then save.</li>
        <li>Close the Zappr window and double-click start.bat again.</li>
      </ol>
      <p className="text-sm text-soft">Never use your normal Gmail password, and never share the 16 letters.</p>
    </div>
  )
}
