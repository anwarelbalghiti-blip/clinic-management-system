import { motion } from "framer-motion";

function SectionTitle({ eyebrow, title, text }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 18 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.65 }}
      className="mx-auto mb-14 max-w-3xl text-center"
    >
      <p className="mb-4 text-sm font-semibold uppercase tracking-[.28em] text-accent">{eyebrow}</p>
      <h2 className="text-3xl font-semibold tracking-tight text-white md:text-5xl">{title}</h2>
      {text && <p className="mt-5 text-lg leading-8 text-slate-300">{text}</p>}
    </motion.div>
  );
}

export default SectionTitle;
