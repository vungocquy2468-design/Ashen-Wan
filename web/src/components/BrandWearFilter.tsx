/** Filter #brand-wear làm sờn chữ cho mọi .wordmark: nhiễu đục lỗ lốm đốm + xô lệch mép nhẹ, giống chữ khắc đá mòn.
 *  Màn vào và màn chat đều đặt ở gốc trang, để logo hai màn giống hệt nhau. */
export default function BrandWearFilter() {
  return <svg className="svg-defs" aria-hidden="true" focusable="false" width="0" height="0">
    <filter id="brand-wear" x="-4%" y="-30%" width="108%" height="160%" colorInterpolationFilters="sRGB">
      <feTurbulence type="fractalNoise" baseFrequency="0.08" numOctaves="2" seed="3" result="warp" />
      <feDisplacementMap in="SourceGraphic" in2="warp" scale="1.6" xChannelSelector="R" yChannelSelector="G" result="rough" />
      <feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="1" seed="11" result="grain" />
      <feColorMatrix in="grain" type="matrix" result="holes"
        values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  14 0 0 0 -8.6" />
      <feComposite in="rough" in2="holes" operator="out" />
    </filter>
  </svg>;
}
