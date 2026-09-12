import { motion } from "framer-motion";

function GlassCard({ children, className = "", delay = 0 }) {
  return (
    <motion.article
      initial={{ opacity: 0, y: 24 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-80px" }}
      transition={{ duration: 0.65, delay, ease: [0.22, 1, 0.36, 1] }}
      className={`rounded-luxury border border-white/10 bg-white/[.07] p-6 shadow-glass backdrop-blur-2xl ${className}`}
    >
      {children}
    </motion.article>
  );
}

export default GlassCard;
