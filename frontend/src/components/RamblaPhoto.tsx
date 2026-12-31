import photo1400 from "../assets/rambla-1400.jpg";
import photo800 from "../assets/rambla-800.jpg";

const PHOTO_PAGE =
  "https://commons.wikimedia.org/wiki/File:Montevideo,_Uruguay._River_Plate._(12454985913).jpg";
const LICENSE_PAGE = "https://creativecommons.org/licenses/by/2.0/";

// The Rambla of Montevideo. The license asks for the credit, so keep it with the photo.
export default function RamblaPhoto() {
  return (
    <figure className="rambla">
      <img
        src={photo1400}
        srcSet={`${photo800} 800w, ${photo1400} 1400w`}
        sizes="(min-width: 720px) 60vw, 100vw"
        width={1400}
        height={1727}
        alt=""
      />
      <figcaption>
        <a href={PHOTO_PAGE} target="_blank" rel="noopener noreferrer">
          Rambla de Montevideo, Lynda
        </a>
        <a href={LICENSE_PAGE} target="_blank" rel="noopener noreferrer">
          CC BY 2.0
        </a>
      </figcaption>
    </figure>
  );
}
