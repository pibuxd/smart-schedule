import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { buttonLook } from '../../components/ui/button-look'
import { CardTitle, PageTitle, SectionTitle } from '../../components/ui/heading'
import { Wordmark } from '../../components/Wordmark'
import { Card } from '../../components/ui/card'
import { cn } from '../../lib/cn'
import { OPERATOR } from '../legal/operator'
import scheduleShot from './images/grafik.webp'
import schedulePhoneShot from './images/grafik-telefon.webp'
import availabilityShot from './images/kiedy-moge.webp'
import myScheduleShot from './images/moj-grafik.webp'
import requestShot from './images/prosba.webp'

/** Keeps a one-letter word with the next one: "i hoteli", never "i" alone at the end of a line. */
const NBSP = '\u00a0'
const PAGE = 'mx-auto w-full max-w-[1080px] px-4 sm:px-8'
const TEXT_LINK = 'whitespace-nowrap text-accent underline underline-offset-4'

/**
 * The home page of grafikomat.app, for everyone who is not logged in (docs/spec.md, "Strona główna z logowaniem"). Most
 * people come here to log in, so the form (`login`) stays in the first view of a phone; what Grafikomat does is right
 * under it. The longer story, with the words people search for, is /grafik-pracy (frontend/grafik-pracy.html).
 * Say only what Grafikomat does today. The pictures are real screens with the demo data.
 */
export function HomePage({ login }: { login: ReactNode }) {
  return (
    <>
      {/* The same page answers at /logowanie; search engines should show the site's own address. */}
      <link rel="canonical" href="https://grafikomat.app/" />
      <main>
        <section className="squared-paper border-b border-line">
          <div className={cn(PAGE, 'pt-5 pb-10 lg:pb-16')}>
            <Wordmark />
            <div className="mt-6 grid gap-6 lg:mt-14 lg:grid-cols-[1fr_24rem] lg:grid-rows-[auto_1fr] lg:gap-x-16 lg:gap-y-8">
              <div className="grid content-start gap-3 sm:gap-5">
                <PageTitle className="tracking-tight sm:text-hero sm:leading-none">
                  Grafikomat układa grafik pracy za Ciebie
                </PageTitle>
                <p className="m-0 max-w-[34rem] sm:text-lg">
                  Dla piekarni, kawiarni, restauracji i{NBSP}hoteli.{' '}
                  {/* Not on a phone: with large text the button of the form would leave the first view. */}
                  <span className="hidden sm:inline">
                    Zespół zaznacza, kiedy może pracować, a{NBSP}Ty naciskasz „Ułóż grafik”.
                  </span>
                </p>
              </div>
              {/* Search engines describe Grafikomat with the page, not with the form and its list of countries. */}
              <Card
                data-nosnippet
                className="sm:p-6 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:self-start"
              >
                {login}
              </Card>
              <div className="grid justify-items-start gap-3">
                <p className="m-0 max-w-[26rem]">
                  Prowadzisz lokal? Masz 30 dni na wypróbowanie wszystkiego za darmo.
                </p>
                <OwnerLinks />
              </div>
            </div>
          </div>
        </section>

        <div className={cn(PAGE, 'grid gap-14 py-12 lg:gap-20 lg:py-20')}>
          <section className="grid gap-5">
            <Words title="Automatyczny grafik pracy">
              Program dobiera ludzi do zmian: patrzy na dyspozycje, stanowiska i{NBSP}odpoczynek między zmianami. Dostajesz
              szkic, poprawiasz, co chcesz, i{NBSP}publikujesz.
            </Words>
            <picture>
              {/* On a phone the whole schedule would be too small to read: the day and the first people, larger. */}
              <source media="(width < 40rem)" srcSet={schedulePhoneShot} width={960} height={1000} />
              <img
                src={scheduleShot}
                width={2480}
                height={1600}
                alt="Szkic grafiku na luty: przy każdym dniu osoby i ich godziny, od rana do nocy."
                decoding="async"
                className="block h-auto w-full rounded-lg border border-line shadow-card"
              />
            </picture>
          </section>

          <div className="grid gap-12 md:grid-cols-3 md:grid-rows-[auto_auto_auto] md:gap-x-8 md:gap-y-3">
            <Feature
              title="Dyspozycje w kalendarzu"
              shot={availabilityShot}
              alt="Ekran „Kiedy mogę” na telefonie: kalendarz miesiąca z dniami „Mogę”, „Chętnie” i „Nie mogę”."
            >
              Każdy zaznacza, kiedy może pracować, i{NBSP}wysyła. Od razu widzisz, kto jeszcze tego nie zrobił.
            </Feature>
            <Feature
              title="Prośby zwykłymi słowami"
              shot={requestShot}
              alt="Rozmowa z asystentem na telefonie: prośba „Wolę nocki, ale najwyżej dwie z rzędu” i to, co asystent z niej zrozumiał."
            >
              „Wolę nocki, ale najwyżej dwie z rzędu”. Asystent AI rozumie takie zdanie, a{NBSP}program bierze je pod uwagę.
            </Feature>
            <Feature
              title="Grafik w telefonie"
              shot={myScheduleShot}
              alt="Ekran „Mój grafik” na telefonie: najbliższa zmiana, osoby na tej samej zmianie i kolejne dni."
            >
              Pracownik widzi, kiedy i{NBSP}z{NBSP}kim pracuje. Gdy coś mu wypadnie, oddaje zmianę, ktoś się zgłasza, a{NBSP}Ty to
              zatwierdzasz.
            </Feature>
          </div>

          <div className="grid gap-10 sm:grid-cols-2 sm:gap-8">
            <Words title="Godziny i wypłata brutto">
              Grafikomat sumuje godziny z{NBSP}grafiku i{NBSP}te ponad grafik, które zatwierdzisz. Gdy wpiszesz stawki, policzy też
              wypłatę brutto. Ewidencję czasu pracy prowadzisz osobno.
            </Words>
            <Words title="Kilka lokali">
              Każdy lokal ma swój grafik i{NBSP}swoje zasady, a{NBSP}jedna osoba może pracować w{NBSP}kilku. Wszystkie lokale widzisz na
              jednym ekranie.
            </Words>
          </div>

          <section className="grid justify-items-start gap-5 border-t-2 border-ink pt-8">
            <Words title="Wypróbuj Grafikomat w swoim lokalu">
              Podajesz numer telefonu i{NBSP}nazwę firmy, dodajesz lokal i{NBSP}zapraszasz zespół. Pracownicy używają przeglądarki albo
              aplikacji z{' '}
              <a href="https://apps.apple.com/pl/app/grafikomat-grafik-pracy/id6841488892" className={TEXT_LINK}>
                App Store
              </a>{' '}
              i{' '}
              <a href="https://play.google.com/store/apps/details?id=pl.grafikomat.app" className={TEXT_LINK}>
                Google Play
              </a>
              .
            </Words>
            <OwnerLinks />
          </section>
        </div>
      </main>
      <Footer />
    </>
  )
}

/** For whoever runs a venue: try it, or read more (a page outside the app, plain HTML, so a plain link). */
function OwnerLinks() {
  return (
    <div className="flex flex-wrap gap-4">
      <Link to="/rejestracja" className={cn(buttonLook({ variant: 'secondary' }), 'no-underline')}>
        Załóż konto firmy
      </Link>
      <a href="/grafik-pracy" className={cn(buttonLook({ variant: 'quiet' }), 'no-underline')}>
        Zobacz, jak to działa
      </a>
    </div>
  )
}

function Words({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid content-start gap-2">
      <SectionTitle>{title}</SectionTitle>
      <p className="m-0 max-w-[42rem]">{children}</p>
    </div>
  )
}

/** Heading, text and a phone screen. Side by side, the three pictures start at one height (subgrid). */
function Feature({ title, shot, alt, children }: { title: string; shot: string; alt: string; children: ReactNode }) {
  return (
    <section className="grid gap-3 md:row-span-3 md:grid-rows-subgrid">
      <SectionTitle>{title}</SectionTitle>
      <p className="m-0">{children}</p>
      <img
        src={shot}
        width={780}
        height={1120}
        alt={alt}
        loading="lazy"
        decoding="async"
        className="mt-1 block h-auto w-full max-w-[390px] rounded-lg border border-line shadow-card"
      />
    </section>
  )
}

/** How to reach whoever runs Grafikomat, the legal pages and the copyright line; the same as in grafik-pracy.html. */
function Footer() {
  const contact = 'inline-flex min-h-(--touch) items-center text-accent underline underline-offset-4'
  const link = 'inline-flex min-h-(--touch) items-center underline underline-offset-4'
  return (
    <footer className="border-t border-line bg-surface">
      <div className={cn(PAGE, 'grid gap-6 py-8')}>
        <section className="grid gap-1">
          <CardTitle>Kontakt</CardTitle>
          <address className="flex flex-wrap gap-x-8 not-italic">
            <a href={`mailto:${OPERATOR.email}`} className={contact}>
              {OPERATOR.email}
            </a>
            <a href={`tel:${OPERATOR.phone.replace(/ /g, '')}`} className={cn(contact, 'whitespace-nowrap')}>
              {OPERATOR.phone}
            </a>
          </address>
        </section>
        <div className="flex flex-wrap items-center gap-x-6 text-sm text-ink-muted">
          <Link to="/prywatnosc" className={link}>
            Polityka prywatności
          </Link>
          <Link to="/umowa-powierzenia" className={link}>
            Umowa powierzenia danych
          </Link>
          <p className="m-0 flex min-h-(--touch) items-center sm:ml-auto">©{NBSP}2026 Grafikomat</p>
        </div>
      </div>
    </footer>
  )
}
