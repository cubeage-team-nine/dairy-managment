import { Link } from 'react-router-dom'
import RoutePath from '../../../core/constants/routes.constant.js'

const DOCUMENTS = {
  terms: {
    title: 'Terms of Service',
    updated: '30 December 2026',
    sections: [
      {
        heading: '1. Platform Scope',
        body: 'Smart Dairy Manager (GauVikas) provides farm, animal, milk production, feed, health, veterinary request, marketplace, and financial record-keeping tools for authorized Farmer, Doctor, and Admin accounts.',
      },
      {
        heading: '2. Account Responsibility',
        body: 'Users are responsible for maintaining the confidentiality of their login credentials and ensuring that farm, animal, milk supply, and medical records entered under their account are accurate.',
      },
      {
        heading: '3. Veterinary & Clinical Disclaimer',
        body: 'Clinical records, mastitis entries, DMI estimates, and doctor requests support record-keeping and veterinary coordination. They do not replace professional veterinary examination or diagnosis.',
      },
      {
        heading: '4. Record Integrity',
        body: 'Historical animal lifecycle, milk settlement, financial reversal, and medical records are preserved for auditability and cannot be arbitrarily erased.',
      },
    ],
  },
  privacy: {
    title: 'Privacy Policy',
    updated: '30 December 2026',
    sections: [
      {
        heading: '1. Information We Collect',
        body: 'We collect account registration details (name, email, mobile number, village, PIN code, and veterinary registration details for Doctors) along with farm, animal, production, health, and financial records you submit.',
      },
      {
        heading: '2. Role-Based Access & Sharing',
        body: 'Your farm and animal records are scoped to your account. Veterinarians only receive animal and health context for requests they are offered or assigned, and marketplace listings only expose approved listing details and village location.',
      },
      {
        heading: '3. Local Offline Storage',
        body: 'When you explicitly trust a device for offline entry, pending entries are stored locally in your browser until synchronized with the server. Avoid trusting shared or public devices.',
      },
      {
        heading: '4. Contact',
        body: 'For privacy or account questions, contact hello@smartdairymanager.com.',
      },
    ],
  },
}

export default function LegalPage({ doc = 'terms' }) {
  const content = DOCUMENTS[doc] || DOCUMENTS.terms

  return (
    <section className="mx-auto max-w-3xl marketing-section px-4 sm:px-6">
      <div className="rounded-xl border border-border bg-card p-6 shadow-sm sm:p-8">
        <p className="text-xs font-medium uppercase tracking-wide text-primary">Smart Dairy Manager</p>
        <h1 className="mt-2 text-2xl font-semibold text-foreground sm:text-3xl">{content.title}</h1>
        <p className="mt-1 text-xs text-muted-foreground">Last updated: {content.updated}</p>

        <div className="mt-5 space-y-4">
          {content.sections.map((section) => (
            <div key={section.heading}>
              <h2 className="text-base font-semibold text-foreground">{section.heading}</h2>
              <p className="mt-1 text-sm leading-6 text-muted-foreground">{section.body}</p>
            </div>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-4 border-t border-border pt-5 text-sm">
          <Link to={RoutePath.SIGNUP} className="font-medium text-primary hover:underline">
            ← Back to Sign Up
          </Link>
          <Link
            to={doc === 'terms' ? RoutePath.PRIVACY : RoutePath.TERMS}
            className="text-muted-foreground hover:text-foreground hover:underline"
          >
            {doc === 'terms' ? 'View Privacy Policy' : 'View Terms of Service'}
          </Link>
        </div>
      </div>
    </section>
  )
}
