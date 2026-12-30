import Link from 'next/link';
import { ArrowUpRight, ArrowRight, Waves, ScanLine, Camera, Layers3, ClipboardCheck, MapPin, ShieldCheck, ChartNoAxesCombined } from 'lucide-react';
import { BACKEND_URL } from '../lib/api/client';

export default function LandingPage() {
  return <div className="fs-landing">
    <header className="fs-nav fs-container">
      <Link href="/" className="fs-brand"><span className="fs-mark"><Waves size={23}/></span><span>FloodSense<span className="fs-brand-dot">.</span></span></Link>
      <nav aria-label="Main navigation"><a href="#workflow">How it works</a><a href="#evidence">Research</a><Link href="/studio?tab=cases">Case log</Link></nav>
      <Link href="/studio" className="fs-button primary">Open workspace <ArrowUpRight size={17}/></Link>
    </header>
    <main>
      <section className="fs-hero fs-container">
        <div className="fs-hero-copy">
          <span className="fs-kicker"><span className="fs-dot"/> FLOOD INTELLIGENCE FOR INDIA</span>
          <h1>See the impact.<br/><em>Respond with clarity.</em></h1>
          <p>Turn newly captured aerial flood images into inspectable segmentation maps and evidence-based assessments. Built for researchers and future disaster-response pilots.</p>
          <div className="fs-actions"><Link href="/studio" className="fs-button primary large"><ScanLine size={20}/> Analyze an image <ArrowRight size={18}/></Link><Link href="/studio?sample=7434" className="fs-button secondary large">Explore a sample</Link></div>
          <div className="fs-hero-note"><ShieldCheck size={20}/><span>Research prototype. No emergency dispatch or route-safety certification.</span></div>
        </div>
        <div className="fs-hero-visual">
          <div className="fs-photo-frame">
            <div className="fs-photo-head"><span><span className="fs-dot"/> IMAGE INTELLIGENCE</span><span>FLOODNET · EXAMPLE</span></div>
            <div className="fs-photo-duo">
              <figure><img src="/samples/flooded-demo.jpg" alt="FloodNet aerial photo of inundated houses and roads"/><figcaption>Original image</figcaption></figure>
              <figure><img src="/samples/flooded-demo-overlay.jpg" alt="SegFormer-B2 prediction overlaid on the same aerial image"/><figcaption>Model overlay</figcaption></figure>
            </div>
            <div className="fs-photo-footer"><span><i style={{background:'#0284c7'}}/> Water</span><span><i style={{background:'#ff0000'}}/> Flooded building</span><span><i style={{background:'#a09614'}}/> Flooded road</span><span>Training example</span></div>
          </div>
          <div className="fs-photo-callout"><ScanLine size={22}/><div><strong>Pixel-level understanding</strong><small>10 land-cover and flood-related classes</small></div></div>
        </div>
      </section>
      <section id="evidence" className="fs-container fs-evidence">
        <div><span>Held-out evaluation · compact FloodNet</span><strong>67.96<small>%</small></strong><p>Mean IoU</p></div>
        <div><span>Across valid labeled pixels</span><strong>90.67<small>%</small></strong><p>Pixel accuracy</p></div>
        <div><span>Unseen split images</span><strong>448</strong><p>Test scenes</p></div>
        <div><span>Transparent research</span><strong>10</strong><p>Semantic classes</p></div>
      </section>
      <section id="workflow" className="fs-container fs-section">
        <div className="fs-section-heading"><h2>One image. A clearer picture.</h2><p>Inspect the evidence before drawing conclusions.</p></div>
        <div className="fs-feature-grid">
          <article><span><Camera/></span><h3>Capture or upload</h3><p>Use a recent drone photograph, or try an annotated sample. Images are processed on demand.</p></article>
          <article><span><Layers3/></span><h3>Inspect the prediction</h3><p>Compare the original with the class mask, adjustable overlay and confidence map.</p></article>
          <article><span><ClipboardCheck/></span><h3>Record for review</h3><p>Export a research assessment and save a local case record with an optional location note.</p></article>
        </div>
        <div className="fs-lower-grid">
          <article className="fs-promo"><MapPin size={28}/><h3>Prepared for a pilot</h3><p>Review case records and export structured data for a future authorized district workflow.</p><Link href="/studio?tab=cases">Open case log <ArrowUpRight size={15}/></Link></article>
          <article className="fs-promo light"><ChartNoAxesCombined size={28}/><h3>Evidence, openly reported</h3><p>Explore held-out results, annotation comparisons and limitations of the trained models.</p><Link href="/studio?tab=evaluation">Explore model evaluation <ArrowUpRight size={15}/></Link></article>
        </div>
      </section>
    </main>
    <footer className="fs-container fs-footer"><Link href="/" className="fs-brand"><span className="fs-mark"><Waves size={20}/></span>FloodSense.</Link><p>Academic research project · Not an official government service</p><div><Link href="/signin">Conversational studio</Link><a href={BACKEND_URL+'/research'}>Advanced research tools</a><Link href="/3d">3D illustration</Link></div></footer>
  </div>;
}
