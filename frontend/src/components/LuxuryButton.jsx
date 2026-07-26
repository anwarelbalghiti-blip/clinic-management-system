import { motion } from "framer-motion";

function LuxuryButton({ children, variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-gradient-to-r from-primary via-secondary to-accent text-white shadow-glow",
    ghost: "border border-white/10 bg-white/[.06] text-white hover:bg-white/[.1]",
    subtle: "border border-white/10 bg-white text-night hover:bg-white/90",
  }[variant];

  return (
    <motion.button
      whileHover={{ y: -2, scale: 1.01 }}
      whileTap={{ scale: 0.97 }}
      className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-2xl px-5 font-semibold transition ${styles} ${className}`}
      {...props}
    >
      {children}
    </motion.button>
  );
}

export default LuxuryButton;
