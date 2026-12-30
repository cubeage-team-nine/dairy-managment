/**
 * GauVikas Logo
 * Place the logo file at:  public/Img/gauVikas-logo.png
 */
function Logo({ iconOnly = false, compact = false }) {
  return (
    <img
      src="/Img/GauVikas Logo.png"
      alt="GauVikas"
      className={iconOnly ? 'h-8 w-8 object-contain' : compact ? 'h-10 w-[3.4rem] object-contain sm:h-12 sm:w-16' : 'h-16 w-auto object-contain'}
    />
  )
}

export default Logo
