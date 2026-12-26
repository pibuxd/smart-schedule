import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { buttonLook } from '../../components/ui/button-look'
import { Wordmark } from '../../components/Wordmark'
import { cn } from '../../lib/cn'
import scheduleShot from './images/grafik.webp'
import availabilityShot from './images/kiedy-moge.webp'
import myScheduleShot from './images/moj-grafik.webp'
import requestShot from './images/prosba.webp'

const PAGE = 'mx-auto w-full max-w-[1080px] px-4 sm:px-8'
const TEXT_LINK = 'text-accent underline underline-offset-4'

/**
 * The home page of grafikomat.app, for everyone who is not logged in (docs/spec.md, "Strona główna z logowaniem"). Most
 * people come here to log in, so the form (`login`) stays in the first view of a phone; what Grafikomat does is right
 * under it. The longer story, with the words people search for, is /grafik-pracy (frontend/grafik-pracy.html).
 * Say only what Grafikomat does today. The pictures are real screens with the demo data.
 */
export function HomePage({ login }: { login: ReactNode }) {
  return (
    <>
      <main>
        <section className="squared-paper border-b border-line">
          <div className={cn(PAGE, 'pt-5 pb-10 lg:pb-16')}>
            <Wordmark />
            <div className="mt-6 grid gap-6 lg:mt-14 lg:grid-cols-[1fr_24rem] lg:grid-rows-[auto_1fr] lg:gap-x-16 lg:gap-y-8">
              <div className="grid content-start gap-3 sm:gap-5">
                <h1 className="m-0 text-2xl font-extrabold tracking-tight sm:text-hero sm:leading-none">
                  Grafikomat układa grafik pracy za Ciebie
                </h1>
                <p className="m-0 max-w-[34rem] sm:text-lg">
                  Dla piekarni, kawiarni, restauracji i hoteli. Zespół zaznacza, kiedy może pracować, a Ty naciskasz
                  „Ułóż grafik”.
                </p>
              </div>
              {/* Search engines describe Grafikomat with the page, not with the form and its list of countries. */}
              <div
                data-nosnippet
                className="rounded-lg border border-line bg-surface p-4 sm:p-6 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:self-start"
              >
                {login}
              </div>
              <div className="grid justify-items-start gap-3">
                <p className="m-0 max-w-[26rem]">
                  Prowadzisz lokal? Masz 30 dni na wypróbowanie wszystkiego. Nie podajesz karty.
                </p>
                <RegisterLink />
              </div>
            </div>
          </div>
        </section>

        <div className={cn(PAGE, 'grid gap-14 py-12 lg:gap-20 lg:py-20')}>
          <section className="grid gap-5">
            <Words title="Automatyczny grafik pracy">
              Program dobiera ludzi do zmian: patrzy na dyspozycje, stanowiska i odpoczynek między zmianami. Dostajesz
              szkic, poprawiasz, co chcesz, i publikujesz.
            </Words>
            <div className="overflow-hidden rounded-lg border border-line">
              {/* On a phone the whole table would be too small to read, so its left part shows, larger. */}
              <img
                src={scheduleShot}
                width={2380}
                height={1440}
                alt="Szkic grafiku na luty: przy każdym dniu osoby na zmianie rannej, popołudniowej i nocnej oraz przycisk „Opublikuj”."
                decoding="async"
                className="block h-auto w-[820px] max-w-none sm:w-full"
              />
            </div>
          </section>

          <div className="grid gap-12 sm:grid-cols-3 sm:grid-rows-[auto_auto_auto] sm:gap-x-8 sm:gap-y-3">
            <Feature
              title="Dyspozycje w kalendarzu"
              shot={availabilityShot}
              alt="Ekran „Kiedy mogę” na telefonie: kalendarz miesiąca z dniami „Mogę”, „Chętnie” i „Nie mogę”."
            >
              Każdy zaznacza, kiedy może pracować, i wysyła. Od razu widzisz, kto jeszcze tego nie zrobił.
            </Feature>
            <Feature
              title="Prośby zwykłymi słowami"
              shot={requestShot}
              alt="Rozmowa z asystentem na telefonie: prośba „Wolę nocki, ale najwyżej dwie z rzędu” i to, co asystent z niej zrozumiał."
            >
              „Wolę nocki, ale najwyżej dwie z rzędu”. Asystent AI rozumie takie zdanie, a program bierze je pod uwagę.
            </Feature>
            <Feature
              title="Grafik w telefonie"
              shot={myScheduleShot}
              alt="Ekran „Mój grafik” na telefonie: najbliższa zmiana, osoby na tej samej zmianie i kolejne dni."
            >
              Pracownik widzi, kiedy i z kim pracuje. Gdy coś mu wypadnie, oddaje zmianę, ktoś się zgłasza, a Ty to
              zatwierdzasz.
            </Feature>
          </div>

          <div className="grid gap-10 sm:grid-cols-2 sm:gap-8">
            <Words title="Godziny i wypłata brutto">
              Grafikomat sumuje godziny z grafiku i te ponad grafik, które zatwierdzisz. Gdy wpiszesz stawki, policzy też
              wypłatę brutto. Ewidencję czasu pracy prowadzisz osobno.
            </Words>
            <Words title="Kilka lokali">
              Każdy lokal ma swój grafik i swoje zasady, a jedna osoba może pracować w kilku. Wszystkie lokale widzisz na
              jednym ekranie.
            </Words>
          </div>

          <section className="grid justify-items-start gap-5 border-t-2 border-ink pt-8">
            <Words title="Wypróbuj Grafikomat w swoim lokalu">
              Podajesz numer telefonu i nazwę firmy, dodajesz lokal i zapraszasz zespół. Pracownicy używają przeglądarki albo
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
            <div className="flex flex-wrap gap-4">
              <RegisterLink />
              {/* A page outside the app (plain HTML), so a plain link. */}
              <a href="/grafik-pracy" className={cn(buttonLook({ variant: 'quiet' }), 'no-underline')}>
                Zobacz, jak to działa
              </a>
            </div>
          </section>
        </div>
      </main>
      <footer className={cn(PAGE, 'flex flex-wrap gap-x-6 pb-8 text-sm text-ink-muted')}>
        <FooterLinks />
      </footer>
    </>
  )
}

function RegisterLink() {
  return (
    <Link to="/rejestracja" className={cn(buttonLook({ variant: 'secondary' }), 'no-underline')}>
      Załóż firmę
    </Link>
  )
}

function Words({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid content-start gap-2">
      <h2 className="m-0 text-xl font-extrabold">{title}</h2>
      <p className="m-0 max-w-[42rem]">{children}</p>
    </div>
  )
}

/** Heading, text and a phone screen. Side by side, the three pictures start at one height (subgrid). */
function Feature({ title, shot, alt, children }: { title: string; shot: string; alt: string; children: ReactNode }) {
  return (
    <section className="grid gap-3 sm:row-span-3 sm:grid-rows-subgrid">
      <h2 className="m-0 text-xl font-extrabold">{title}</h2>
      <p className="m-0">{children}</p>
      <img
        src={shot}
        width={780}
        height={1072}
        alt={alt}
        loading="lazy"
        decoding="async"
        className="mt-1 block h-auto w-full max-w-[390px] rounded-lg border border-line"
      />
    </section>
  )
}

function FooterLinks() {
  const link = 'inline-flex min-h-(--touch) items-center underline underline-offset-4'
  return (
    <>
      <Link to="/prywatnosc" hash="kto" className={link}>
        Kontakt
      </Link>
      <Link to="/prywatnosc" className={link}>
        Polityka prywatności
      </Link>
      <Link to="/umowa-powierzenia" className={link}>
        Umowa powierzenia danych
      </Link>
    </>
  )
}
