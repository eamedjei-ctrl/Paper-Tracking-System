import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="card empty">
      That page doesn't exist. <Link to="/">Go to the overview</Link>
    </div>
  );
}
